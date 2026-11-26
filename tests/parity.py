"""Holds Sleeve's disks to those of the project it was taken from, byte for
byte, with that project's own disk tool.

    python3 tests/parity.py SOURCE
    SLEEVE_SOURCE=SOURCE python3 tests/parity.py

SOURCE is a checkout of that project, Pinion. Without one, the script says
so and exits cleanly, so it can run anywhere. With one, it loads Pinion's
`tools/pinion` into this process with its build directory moved to a
temporary one, and for each folder makes the disk with Pinion's
`disk image` and with `sleeve make` in Pinion's profile: track 1 marked bad,
mtools' boot sector, Pinion's label, serial and time. The two must be the
same bytes, and the bytes used and free that Pinion reports must be the
manifest's.

The folders: what Pinion ships, staged as `disk image` stages it (which
builds the game first, as Pinion's tool does), then folders at the edges:
empty, empty files, one cluster on each side of track 1, a file across it,
a full disk, and the root's 223 files. Nothing in SOURCE is written but
its own build products."""
import importlib.machinery
import importlib.util
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith("--")]
given = args[0] if args else os.environ.get("SLEEVE_SOURCE")
if not given or not (Path(given).expanduser() / "tools" / "pinion").is_file():
    print("parity: skipped, no source checkout (pass its path, or set SLEEVE_SOURCE)")
    sys.exit(0)
source = Path(given).expanduser().resolve()
work = Path(tempfile.mkdtemp(prefix="sleeve-parity-"))

sys.path.insert(0, str(source / "tools"))     # where tools/pinion finds its own modules
loader = importlib.machinery.SourceFileLoader("pinion_tool", str(source / "tools" / "pinion"))
spec = importlib.util.spec_from_loader("pinion_tool", loader)
pinion = importlib.util.module_from_spec(spec)
loader.exec_module(pinion)
pinion.BUILD = str(work / "build")
pinion.say = lambda *a, **k: None
os.makedirs(pinion.BUILD)

cc = os.environ.get("CC", "cc")
subprocess.run([cc, "-std=c11", "-O2", str(root / "main.c"), str(root / "sleeve.c"), "-o",
                str(work / "sleeve")], check=True)
profile = ["--bad-track", str(pinion.DEAD_TRACK), "--mtools", "--label", pinion.LABEL,
           "--serial", pinion.SERIAL, "--time", pinion.EPOCH]


def folder(name, files):
    d = work / name
    d.mkdir()
    for n, data in files:
        (d / n).write_bytes(data)
    return d


rng = random.Random(36)
usable = pinion.USABLE_BYTES
folders = [
    ("empty", folder("empty", [])),
    ("empty files", folder("zeros", [("A", b""), ("B.TXT", b"")])),
    ("three clusters, then track 1", folder("before", [("A.BIN", rng.randbytes(3 * 512))])),
    ("a file across track 1", folder("across", [("ACROSS.BIN", rng.randbytes(4 * 512 + 1)),
                                                 ("AFTER", rng.randbytes(700))])),
    ("a full disk", folder("full", [("FULL.BIN", rng.randbytes(usable - 512)), ("LAST", b"x")])),
    ("223 files", folder("many", [(f"F{i:03}.DAT", rng.randbytes(i * 37)) for i in range(223)])),
]
try:
    folders.insert(0, ("what Pinion ships", Path(pinion.stage())))
except Exception as e:  # noqa: BLE001  a tree that does not build is said, not hidden
    print(f"parity: could not stage what Pinion ships ({type(e).__name__}: {e}); the edges only")

bad = 0
for what, d in folders:
    said = pinion.disk_image([str(d)])
    theirs = Path(pinion.BUILD, "pinion.img").read_bytes()
    p = subprocess.run([str(work / "sleeve"), "make", str(d), "-o", str(work / "ours.img"),
                        "-m", str(work / "ours.txt"), *profile], capture_output=True, text=True)
    if p.returncode:
        print(f"parity: {what}: sleeve refused: {p.stderr.strip()}")
        bad += 1
        continue
    ours = (work / "ours.img").read_bytes()
    manifest = (work / "ours.txt").read_text()
    used = int(re.search(r"^used (\d+)", manifest, re.M).group(1))
    free = int(re.search(r"^free (\d+)", manifest, re.M).group(1))
    m = re.search(r"([\d,]+) bytes used, ([\d,]+) free", said)
    numbers = tuple(int(x.replace(",", "")) for x in m.groups())
    if ours != theirs:
        first = next(i for i in range(len(ours)) if ours[i] != theirs[i])
        print(f"parity: {what}: the disks differ, first at byte {first:,}")
        bad += 1
    elif numbers != (used, free):
        print(f"parity: {what}: Pinion says {numbers} used and free, the manifest {(used, free)}")
        bad += 1
    else:
        files = manifest.count("\nfile ")
        print(f"parity: {what}: same {len(ours):,} bytes, {files} files, {used:,} used, {free:,} free, "
              f"sha256 {manifest.split()[4][:16]}")
shutil.rmtree(work)
print(f"parity: {len(folders) - bad} of {len(folders)} disks match byte for byte")
sys.exit(1 if bad else 0)
