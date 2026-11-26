"""The reference for locket.c and main.c: the same disk and the same
manifest, in Python, for the tests to hold the C to. FORMAT.md describes
both. Nobody needs it to use Locket.

    make(files, label=None, serial=0, time=0, bad=(), mtools=False) -> bytes
    manifest(disk, whole=True) -> str

files is [(name, data, time)], written in that order."""
import datetime
import hashlib
import re
import struct

BYTES, SECTOR, SYSTEM, LAST, TRACK, ENTRIES = 1_474_560, 512, 33, 2848, 36, 224
FAT1, FAT2, FATSZ, ROOT = 1, 10, 9, 19
BAD, END = 0xFF7, 0xFFF
NAME = re.compile(r"^[A-Z0-9!#$%&()\-@^_`{}~]{1,8}(\.[A-Z0-9!#$%&()\-@^_`{}~]{1,3})?$")
LABEL = re.compile(r"^[A-Z0-9!#$%&()\-@^_`{}~][A-Z0-9!#$%&()\-@^_`{}~ ]{0,10}$")

BPB = bytes([0xEB, 0x3C, 0x90]) + b"LOCKET  " + struct.pack(
    "<HBHBHHBHHHIIBBB", 512, 1, 1, 2, 224, 2880, 0xF0, 9, 18, 2, 0, 0, 0, 0, 0x29)
OURS = bytes.fromhex("fafc31c08ed88ed0bc007cfbbe617cac84c07409b40ebb0700cd10ebf231c0cd16cd19")
WORDS = b"This disk does not start a computer.\r\nTake it out and press a key.\r\n\0"
MTOOLS = bytes.fromhex("fa31c08ed88ec0fcb90001be007cbf0080f3a5ea56000008b80102bb007cba8000"
                       "b90100cd137205ea007c0000cd19")
PARTITION = bytes.fromhex("80000100010112 4f 00000000 400b0000".replace(" ", ""))


def name11(name):
    base, _, ext = name.partition(".")
    return base.ljust(8).encode() + ext.ljust(3).encode()


def dos_time(t):
    t = min(max(t, 315532800), 4354819199)
    d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    return (d.year - 1980) << 9 | d.month << 5 | d.day, d.hour << 11 | d.minute << 5 | d.second // 2


def next_of(disk, c):
    w = struct.unpack_from("<H", disk, FAT1 * SECTOR + c * 3 // 2)[0]
    return (w >> 4 if c & 1 else w) & 0xFFF


def set_next(disk, c, v):
    o = FAT1 * SECTOR + c * 3 // 2
    w = struct.unpack_from("<H", disk, o)[0]
    w = (w & 0x000F) | v << 4 if c & 1 else (w & 0xF000) | v
    struct.pack_into("<H", disk, o, w)


def offset(c):
    return (SYSTEM + c - 2) * SECTOR


def entry(name, attr, t, first, size):
    date, time = dos_time(t)
    return name + struct.pack("<BBBHHHHHHHI", attr, 0, 0, time, date, date, 0, time, date, first, size)


def make(files, label=None, serial=0, time=0, bad=(), mtools=False):
    if label is not None and not LABEL.match(label):
        raise ValueError("a label that is not 1 to 11 upper-case characters")
    if len(files) > ENTRIES - (label is not None):
        raise ValueError("more files than the root directory holds")
    names = []
    for name, _, _ in files:
        if not NAME.match(name):
            raise ValueError(f"{name} is not an upper-case 8.3 name")
        if name11(name) in names:
            raise ValueError("two files with one name")
        names.append(name11(name))
    if any(not 1 <= t < 80 for t in bad):
        raise ValueError("a bad track outside 1 to 79")
    free = LAST - 1 - TRACK * len(set(bad))
    if sum(-(-len(data) // SECTOR) for _, data, _ in files) > free:
        raise ValueError("more than the disk holds")

    disk = bytearray(BYTES)
    disk[:len(BPB)] = BPB
    struct.pack_into("<I", disk, 39, serial)
    disk[43:54] = (label or "NO NAME").ljust(11).encode()
    disk[54:62] = b"FAT12   "
    if mtools:
        disk[3:11] = b"MTOO4049"
        disk[0x3E:0x3E + len(MTOOLS)] = MTOOLS
        disk[0x1BE:0x1BE + 16] = PARTITION
    else:
        code = OURS + WORDS
        disk[0x3E:0x3E + len(code)] = code
    disk[510:512] = b"\x55\xaa"
    set_next(disk, 0, 0xFF0)
    set_next(disk, 1, END)
    for t in set(bad):
        for c in range(t * TRACK - SYSTEM + 2, (t + 1) * TRACK - SYSTEM + 2):
            set_next(disk, c, BAD)

    root = []
    if label is not None:
        root.append(entry(label.ljust(11).encode(), 0x08, time, 0, 0))
    nxt = 2
    for (_, data, t), name in zip(files, names):
        first = prev = 0
        for at in range(0, len(data), SECTOR):
            while next_of(disk, nxt):
                nxt += 1
            if prev:
                set_next(disk, prev, nxt)
            else:
                first = nxt
            disk[offset(nxt):offset(nxt) + len(data[at:at + SECTOR])] = data[at:at + SECTOR]
            set_next(disk, nxt, END)
            prev = nxt
        root.append(entry(name, 0x20, t, first, len(data)))
    disk[ROOT * SECTOR:ROOT * SECTOR + 32 * len(root)] = b"".join(root)
    disk[FAT2 * SECTOR:(FAT2 + FATSZ) * SECTOR] = disk[FAT1 * SECTOR:(FAT1 + FATSZ) * SECTOR]
    return bytes(disk)


def chain(disk, c):
    out = []
    while 2 <= c <= LAST:
        out.append(c)
        c = next_of(disk, c)
    return out


def runs(cs):
    if not cs:
        return "-"
    out, i = [], 0
    while i < len(cs):
        j = i
        while j + 1 < len(cs) and cs[j + 1] == cs[j] + 1:
            j += 1
        out.append(f"{cs[i]}" if i == j else f"{cs[i]}-{cs[j]}")
        i = j + 1
    return ",".join(out)


def manifest(disk, whole=True):
    """The manifest of a disk locket.c writes; it trusts the layout, which
    the C reader checks."""
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    lines = ["locket 1", f"disk {BYTES} {sha(disk) if whole else '-'}",
             f"system {sha(disk[:SYSTEM * SECTOR])}"]
    label, files = None, []
    for i in range(ENTRIES):
        e = disk[ROOT * SECTOR + 32 * i:ROOT * SECTOR + 32 * i + 32]
        if e[0] == 0:
            break
        if e[0] == 0xE5 or e[11] & 0x3F == 0x0F:
            continue
        if e[11] & 0x08:
            label = label or e[:11].decode("latin-1").rstrip(" ")
            continue
        files.append(e)
    serial = struct.unpack_from("<I", disk, 39)[0] if disk[38] == 0x29 else 0
    lines += [f"label {label or '-'}", f"serial {serial:08X}"]
    bad = [c for c in range(2, LAST + 1) if next_of(disk, c) == BAD]
    lines.append(f"bad {len(bad)} {runs(bad) if bad else '-'}")
    used = 0
    for e in files:
        name = e[:8].decode("latin-1").rstrip(" ")
        ext = e[8:11].decode("latin-1").rstrip(" ")
        name += "." + ext if ext else ""
        attr, first = e[11], struct.unpack_from("<H", e, 26)[0]
        cs = chain(disk, first)
        size = len(cs) * SECTOR if attr & 0x10 else struct.unpack_from("<I", e, 28)[0]
        data = b"".join(disk[offset(c):offset(c) + SECTOR] for c in cs)[:size]
        lines.append(f"{'dir' if attr & 0x10 else 'file'} {name} {size} {len(cs)} {runs(cs)} {sha(data)}")
        used += len(cs)
    free = sum(1 for c in range(2, LAST + 1) if next_of(disk, c) == 0)
    lines += [f"used {used * SECTOR} {used}", f"free {free * SECTOR} {free}"]
    return "\n".join(lines) + "\n"
