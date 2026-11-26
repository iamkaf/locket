"""The tests. CC picks the compiler (cc by default), which must take GCC's
flags and have AddressSanitizer and UndefinedBehaviorSanitizer.

- sleeve.c compiles freestanding, with no undefined symbols;
- tests/api.c: SHA-256, every refusal, and every kind of damage slv_read finds;
- the C command makes the same disk and manifest as sleeve.py, for random
  folders with and without a label, bad tracks and mtools' boot sector;
- each disk checks against its manifest, whole and read as a device, and
  lists as its manifest;
- damage to a file, the FATs or the system sectors fails the check, and
  damage to free clusters or a bad track fails it only for the whole image;
- full disks, the root's limit, bad names, defaults and SOURCE_DATE_EPOCH;
- where they are installed: the same bytes as GNU mtools' mformat and mcopy,
  fsck.fat calls every disk clean, and mtools reads every file back;
- the disks this version makes are the ones it has always made."""
import atexit
import hashlib
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
sys.dont_write_bytecode = True
import sleeve  # noqa: E402

os.chdir(root)
rng = random.Random(1440)
cc = os.environ.get("CC", "cc")
work = Path(tempfile.mkdtemp(prefix="sleeve-"))
atexit.register(shutil.rmtree, work, True)
os.environ["ASAN_OPTIONS"] = "detect_leaks=0"      # the command frees nothing before it exits
os.environ.pop("SOURCE_DATE_EPOCH", None)
strict = ["-std=c11", "-Wall", "-Wextra", "-Werror"]
sanitized = strict + ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
# The digest of the disks made from the fixed folder below, in both boot sectors.
BLESSED = "e8d687baef002a55db36f327f159448d7a64449364356d4577d6f0eaae1a3e5f"
checked = 0


def run(*command, ok=True, **kw):
    p = subprocess.run([str(c) for c in command], capture_output=True, text=True, **kw)
    if ok and p.returncode:
        sys.exit(f"FAIL: {' '.join(map(str, command))}\n{p.stdout}{p.stderr}")
    return p


def expect(cond, what):
    global checked
    checked += 1
    if not cond:
        sys.exit(f"FAIL: {what}")


# ---------------------------------------------------------------- build

run(cc, *strict, "-Os", "-ffreestanding", "-nostdlib", "-c", "sleeve.c", "-o", work / "free.o")
if shutil.which("nm"):
    undefined = run("nm", "-u", work / "free.o").stdout.split()
    expect(not undefined, f"the freestanding library needs {undefined}")
run(cc, *sanitized, "main.c", "sleeve.c", "-o", work / "sleeve")
run(cc, *sanitized, "tests/api.c", "sleeve.c", "-o", work / "api")
cli = work / "sleeve"

# ---------------------------------------------------------------- the library

out = run(work / "api", ok=False)
expect(out.returncode == 0 and out.stdout.endswith("ok\n"), f"tests/api.c: {out.stdout[-400:]}")
pattern = bytes((i * 7 + (i >> 8)) & 255 for i in range(100000))
for line in out.stdout.splitlines():
    if line.startswith("sha "):
        _, n, h = line.split()
        expect(hashlib.sha256(pattern[:int(n)]).hexdigest() == h, f"SHA-256 of {n} bytes")

# ---------------------------------------------------------------- folders


def folder(files, mtime=None):
    """A fresh folder holding files: [(name, data)]."""
    d = Path(tempfile.mkdtemp(dir=work))
    for name, data in files:
        (d / name).write_bytes(data)
        if mtime is not None:
            os.utime(d / name, (mtime, mtime))
    return d


def flags(label, serial, time, bad, mtools):
    return ([] if label is None else ["--label", label]) + ["--serial", f"{serial:x}", "--time", str(time)] + \
        [a for t in bad for a in ("--bad-track", str(t))] + (["--mtools"] if mtools else [])


def make(d, *args):
    img, man = work / "disk.img", work / "disk.txt"
    p = run(cli, "make", d, "-o", img, "-m", man, *args, ok=False)
    return p, img, man


def random_files(n, room):
    names, files = set(), []
    chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-!#$%&()@^`{}~"
    while len(files) < n:
        base = "".join(rng.choice(chars) for _ in range(rng.randint(1, 8)))
        ext = "".join(rng.choice(chars) for _ in range(rng.randint(0, 3)))
        name = base + ("." + ext if ext else "")
        if name in names:
            continue
        size = rng.choice([0, 1, 511, 512, 513, 1024, rng.randint(0, 4096), rng.randint(0, 60000),
                           rng.randint(0, 300000)])
        size = min(size, max(room, 0))
        room -= -(-size // 512) * 512
        names.add(name)
        files.append((name, rng.randbytes(size)))
    return files


def one(files, label=None, serial=0x1234ABCD, time=1767225600, bad=(), mtools=False):
    """Make the disk both ways and hold the C to the Python; return the image."""
    d = folder(files)
    p, img, man = make(d, *flags(label, serial, time, bad, mtools))
    expect(p.returncode == 0, f"make: {p.stderr}")
    disk = img.read_bytes()
    ordered = sorted(files)
    want = sleeve.make([(n, b, time) for n, b in ordered], label, serial, time, bad, mtools)
    expect(disk == want, f"the C and Python disks differ for {len(files)} files, bad {bad}")
    expect(man.read_text() == sleeve.manifest(want), "the C and Python manifests differ")
    expect(run(cli, "list", img).stdout == man.read_text(), "list is not the manifest")
    run(cli, "check", img, man)
    run(cli, "check", img, man, "--as-device")
    return disk, img, man


for trial in range(60):
    bad = sorted(rng.sample(range(1, 80), rng.choice([0, 0, 1, 1, 2, 5])))
    room = (2847 - 36 * len(bad)) * 512
    n = rng.choice([0, 1, 2, 3, 10, 40, 200])
    label = rng.choice([None, "PINION", "MY GAME", "A", "ELEVEN CHRS"])
    one(random_files(n, room), label, rng.getrandbits(32), rng.randint(0, 5_000_000_000), bad,
        rng.random() < 0.5)

# ---------------------------------------------------------------- damage

files = [("LINUX.COM", rng.randbytes(9000)), ("PINION.DAT", rng.randbytes(40000)), ("ZERO", b"")]
disk, img, man = one(files, "PINION", 0x50494E49, 1767225600, (1,), True)
slack = sleeve.offset(sleeve.chain(disk, 2)[-1]) + 9000 % 512 + 5     # past LINUX.COM's end
cases = {
    "a file's byte": (sleeve.offset(2) + 100, False, False),
    "the second FAT": (10 * 512 + 3, False, False),
    "the boot code": (0x50, False, False),
    "a free cluster": (sleeve.offset(2000), False, True),
    "the bad track": (36 * 512 + 7, False, True),
    "a file's slack": (slack, False, True),
}
for what, (at, whole_ok, device_ok) in cases.items():
    bent = bytearray(disk)
    bent[at] ^= 0x40
    (work / "bent.img").write_bytes(bent)
    expect((run(cli, "check", work / "bent.img", man, ok=False).returncode == 0) == whole_ok,
           f"the whole check of damage to {what}")
    expect((run(cli, "check", work / "bent.img", man, "--as-device", ok=False).returncode == 0) == device_ok,
           f"the device check of damage to {what}")
(work / "short.img").write_bytes(disk[:-1])
expect(run(cli, "check", work / "short.img", man, ok=False).returncode == 1, "a short image")
bent = bytearray(disk)
bent[sleeve.offset(2) + 5] ^= 1
(work / "bent.img").write_bytes(bent)
for how in ([], ["--as-device"]):
    said = run(cli, "check", work / "bent.img", man, *how, ok=False).stderr
    expect("file LINUX.COM" in said, f"the check names the damaged file: {said}")
for at in rng.sample(range(33 * 512), 400):     # never a crash, whatever the system sectors hold
    bent = bytearray(disk)
    bent[at] = rng.randrange(256)
    (work / "bent.img").write_bytes(bent)
    p = run(cli, "check", work / "bent.img", man, ok=False)
    expect(p.returncode in (0, 1) and "Sanitizer" not in p.stderr, f"damage at byte {at}: {p.stderr}")
    expect(p.returncode == (0 if bent == disk else 1), f"damage at byte {at} passed")

# ---------------------------------------------------------------- limits and defaults

for bad, clusters in (((), 2847), ((1,), 2811), ((1, 2, 79), 2739)):
    one([("FULL.BIN", rng.randbytes(clusters * 512))], bad=bad)
    p, _, _ = make(folder([("FULL.BIN", b"x" * (clusters * 512 + 1))]),
                   *[a for t in bad for a in ("--bad-track", str(t))])
    expect(p.returncode == 1 and "over by 512" in p.stderr, f"a byte too many: {p.stderr}")
one([(f"F{i:03}", b"") for i in range(223)], label="PINION")
one([(f"F{i:03}", bytes([i]) * i) for i in range(224)])
p, _, _ = make(folder([(f"F{i:03}", b"") for i in range(224)]), "--label", "PINION")
expect(p.returncode == 1, "224 files and a label")
for name in ("lower.txt", "TOOLONGER.BIN", "A.LONG", "A.B.C", "A B", "IT'S"):
    p, _, _ = make(folder([(name, b"x")]))
    expect(p.returncode == 1 and "refused" in p.stderr, f"the name {name!r}: {p.stderr}")
d = folder([("A", b"x")])
(d / "SUB").mkdir()
expect(make(d)[0].returncode == 1, "a folder inside")
expect(run(cli, "make", work / "nowhere", "-o", work / "x.img", ok=False).returncode == 1, "no folder")
# A mounted disk is a folder: its files must be the manifest's, and only those.
game = [("GAME.COM", b"game" * 300), ("GAME.DAT", rng.randbytes(5000)), ("NIL", b"")]
d = folder(game)
p, img, man = make(d)
expect(run(cli, "check", d, man, ok=False).returncode == 0, "a folder of the same files")
(d / "GAME.DAT").write_bytes(b"other")
expect("GAME.DAT" in run(cli, "check", d, man, ok=False).stderr, "a folder with a changed file")
(d / "GAME.DAT").unlink()
expect(run(cli, "check", d, man, ok=False).returncode == 1, "a folder short of a file")
d = folder(game + [("MORE", b"")])
expect(run(cli, "check", d, man, ok=False).returncode == 1, "a folder with a file too many")
expect(run(cli, ok=False).returncode == 2, "no verb")
expect(run(cli, "check", img, work / "nowhere.txt", ok=False).returncode == 1, "no manifest")
expect(run(cli, "list", work / "nowhere.img", ok=False).returncode == 1, "no disk")

# Each file's own time and the newest for the label; the serial from the disk's hash.
files = [("OLD.TXT", b"old"), ("NEW.TXT", b"new")]
d = folder(files)
os.utime(d / "OLD.TXT", (1000000000, 1000000000))
os.utime(d / "NEW.TXT", (1700000001, 1700000001))
p, img, man = make(d, "--label", "DATES")
expect(p.returncode == 0, f"make: {p.stderr}")
got = img.read_bytes()
zero = sleeve.make([("NEW.TXT", b"new", 1700000001), ("OLD.TXT", b"old", 1000000000)], "DATES", 0, 1700000001)
serial = int.from_bytes(hashlib.sha256(zero).digest()[:4], "big")
expect(got == sleeve.make([("NEW.TXT", b"new", 1700000001), ("OLD.TXT", b"old", 1000000000)], "DATES",
                          serial, 1700000001), "the default times and serial")
os.environ["SOURCE_DATE_EPOCH"] = "1767225600"
p, img, man = make(d, "--serial", "0")
expect(img.read_bytes() == sleeve.make([("NEW.TXT", b"new", 1767225600), ("OLD.TXT", b"old", 1767225600)],
                                       None, 0, 1767225600), "SOURCE_DATE_EPOCH")
del os.environ["SOURCE_DATE_EPOCH"]
for t in (0, 315532799, 4354819200, 2**40):   # held to 1980 and 2107
    one([("T", b"t")], time=t)

# ---------------------------------------------------------------- other tools

mtools = all(shutil.which(t) for t in ("mformat", "mcopy", "mtype")) and \
    "4.0.49" in run("mformat", "--version", ok=False).stdout
if mtools:
    env = dict(os.environ, TZ="UTC", MTOOLS_SKIP_CHECK="1")
    for trial in range(12):
        bad = sorted(rng.sample(range(1, 80), rng.choice([0, 1, 3])))
        files = sorted(random_files(rng.choice([1, 5, 30]), (2847 - 36 * len(bad)) * 512))
        label, serial, time = rng.choice(["PINION", "GAME"]), rng.getrandbits(32), 1767225600 + 2 * trial
        disk, img, _ = one(files, label, serial, time, bad, True)
        their = work / "mtools.img"
        their.unlink(missing_ok=True)
        e = dict(env, SOURCE_DATE_EPOCH=str(time))
        run("mformat", "-C", "-f", "1440", "-N", f"{serial:08x}", "-v", label, "-i", their, "::", env=e)
        blank = bytearray(their.read_bytes())
        for t in bad:            # as Pinion marks track 1: by hand, in both FATs
            for c in range(t * 36 - 31, t * 36 + 5):
                for fat in (1, 10):
                    o = fat * 512 + c * 3 // 2
                    w = blank[o] | blank[o + 1] << 8
                    w = (w & 0x000F) | 0xFF7 << 4 if c & 1 else (w & 0xF000) | 0xFF7
                    blank[o], blank[o + 1] = w & 255, w >> 8
        their.write_bytes(blank)
        d = folder(files)
        for name, _ in files:
            run("mcopy", "-i", their, d / name, "::" + name, env=e)
        expect(their.read_bytes() == disk, f"mtools made other bytes, trial {trial}")
        for name, data in files:
            got = subprocess.run(["mtype", "-i", str(img), "::" + name], capture_output=True, env=env).stdout
            expect(got == data, f"mtools reads {name} back wrong")
else:
    print("test: mtools 4.0.49 not found, so not compared with it")

if shutil.which("fsck.fat"):
    for bad, mt in (((), False), ((), True), ((1,), True), ((1, 40, 79), False)):
        disk, img, _ = one(random_files(20, (2847 - 36 * len(bad)) * 512), "FSCK", 1, 1767225600, bad, mt)
        p = run("fsck.fat", "-n", img, ok=False)
        expect(p.returncode == 0 and "Recovered" not in p.stdout, f"fsck.fat: {p.stdout}")
else:
    print("test: fsck.fat not found, so not run")

# ---------------------------------------------------------------- the same disks as ever

fixed = [(f"FILE{i}.BIN", bytes((i * j) & 255 for j in range(i * 700))) for i in range(12)]
digest = hashlib.sha256()
for mt, bad in ((False, ()), (True, (1,))):
    disk, _, man = one(fixed, "FIXED", 0xC0FFEE, 1767225600, bad, mt)
    digest.update(disk + man.read_bytes())
if "--bless" in sys.argv[1:]:
    text = Path(__file__).read_text().replace(BLESSED, digest.hexdigest())
    Path(__file__).write_text(text)
    print(f"test: blessed {digest.hexdigest()}")
else:
    expect(digest.hexdigest() == BLESSED, f"the fixed disks changed: {digest.hexdigest()}")
print(f"test: ok, {checked} checks")
