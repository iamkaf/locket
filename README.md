<p align="center">
  <a href="https://github.com/iamkaf/locket/actions/workflows/ci.yml"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/github/ci/iamkaf/locket.svg?workflow=ci.yml&amp;branch=main&amp;variant=outline&amp;size=sm&amp;font=geist&amp;mode=dark"><img alt="CI status" src="https://shieldcn.dev/github/ci/iamkaf/locket.svg?workflow=ci.yml&amp;branch=main&amp;variant=outline&amp;size=sm&amp;font=geist&amp;mode=light"></picture></a>
  <a href="https://github.com/iamkaf/locket/releases"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/github/release/iamkaf/locket.svg?variant=outline&amp;size=sm&amp;font=geist&amp;mode=dark"><img alt="Latest release" src="https://shieldcn.dev/github/release/iamkaf/locket.svg?variant=outline&amp;size=sm&amp;font=geist&amp;mode=light"></picture></a>
  <a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="https://shieldcn.dev/badge/license-MIT.svg?variant=outline&amp;size=sm&amp;font=geist&amp;mode=dark"><img alt="MIT license" src="https://shieldcn.dev/badge/license-MIT.svg?variant=outline&amp;size=sm&amp;font=geist&amp;mode=light"></picture></a>
</p>

# Locket

Locket puts a folder of files on a 1.44 MB floppy disk image. Give it a folder, and it gives back:

- **the disk:** a FAT12 image any system can read, 1,474,560 bytes;
- **a manifest:** each file's name, size, clusters and SHA-256, and the bytes used and free;
- **a read-back check** of the image, or of a real floppy, against that manifest.

It is small and predictable:

- **One C file to build,** with no other dependencies. The library is about 4 KB of freestanding C: no C library, no allocation.
- **The same bytes every time** for the same folder and options.
- **The same bytes as GNU mtools**, `mformat` and `mcopy`, when asked.
- **A drive that can't use a track** can still be served: Locket marks the track bad, so nothing is ever written there.

Locket was built for Pinion, a game that has to fit on one floppy disk. It is a sibling of [Heddle](https://github.com/iamkaf/heddle), [Pixzip](https://github.com/iamkaf/pixzip) and [Yapper](https://github.com/iamkaf/yapper), which pack the same game's code, pictures and voice.

## Try it

Pre-built binaries for Linux (x86-64 and arm64), macOS and Windows are attached to each [release](https://github.com/iamkaf/locket/releases).

To build it yourself, you need only a C compiler:

```sh
cc -O2 main.c locket.c -o locket
```

On Windows, use MSVC from a Developer Command Prompt:

```bat
cl /O2 /std:c11 main.c locket.c /Fe:locket.exe
```

Then make a disk from a folder:

```
$ ./locket make game/ -o game.img -m game.txt --label MYGAME
ok: game.img, 3 files, 230,912 bytes used, 1,226,752 free, sha256 7f577dda85967c70
```

The folder must hold only files, with upper-case 8.3 names such as `GAME.EXE`. Locket refuses anything else, and a folder that doesn't fit, saying by how much.

`game.txt` is the manifest:

```
locket 1
disk 1474560 7f577dda85967c70152ff0dede9a3db01fa852f79ed91140458a77393e749aea
system 9b5d2e646a61d27559a4632831fc310862572cc2de9f89365772b6d8da7d449e
label MYGAME
serial 4FA83A7B
bad 0 -
file GAME.DAT 200000 391 2-392 45e961bbd1886b8b503c9769b3b67df264933a6c117a5bf3c3eaaaf0629271a5
file GAME.EXE 30000 59 393-451 629967a92a69cdcf4e9a35687dee494a543893e10ca89174d7fcc857f2c4f6f4
file README.TXT 320 1 452 2bfe7c4fffceaa800b07143c66ba2293abcef4161f995034d7bf6d622957680c
used 230912 451
free 1226752 2396
```

Each file line gives its name, size, clusters, which clusters, and its SHA-256. A file of 320 bytes still takes a whole 512-byte cluster, so what files cost on the disk is `used`, not the sum of their sizes. [FORMAT.md](FORMAT.md) describes every line.

Before it writes anything, `make` reads its own disk back: every file must be where the directory says, with its own bytes.

### Options

| Option | What it does |
|---|---|
| `-o DISK` | Where to write the disk. Required. |
| `-m MANIFEST` | Where to write the manifest. Without it, the manifest is printed. |
| `--label NAME` | The disk's label, up to 11 characters. |
| `--bad-track N` | Marks track N, 1 to 79, bad and leaves it alone. Repeat it for more. |
| `--time UNIX` | Gives every file and the label this time, in Unix seconds. |
| `--serial HEX` | The volume's serial number. |
| `--mtools` | Writes the boot sector mtools 4.0.49's `mformat` writes. |

Without `--time`, each file keeps its own modified time, and the label takes the newest. `SOURCE_DATE_EPOCH` works as `--time` does. Without `--serial`, the serial is the first four bytes of the SHA-256 of the disk made with serial 0, so the same folder gives the same disk.

If a computer starts from one of Locket's disks, it says "This disk does not start a computer. Take it out and press a key."

## Check a disk

```sh
./locket check game.img game.txt          # an image: every byte
sudo ./locket check /dev/sdb game.txt     # a floppy in a USB drive
./locket check /run/media/me/MYGAME game.txt
./locket list game.img                    # the manifest of any 1.44 MB FAT12 disk
```

`check` reads the disk, makes its manifest, and compares the two line by line. It says the first line that differs, and exits with 1.

- **An image file** is read whole, so every byte is checked, free clusters included.
- **A device**, such as a floppy drive, is read only where it matters: the boot sector, the FATs, the root directory, and each file's clusters. A bad track is never read. `--as-device` reads an image this way too.
- **A mounted disk** is a folder, which shows only its files: each must have the manifest's size and hash, and there must be no others.

Before comparing, the reader checks the file system itself: both FATs the same, every chain whole, every file's chain the right length, no cluster shared or lost.

On Linux, reading a device drops what the system has cached of it first, so the bytes come from the disk.

## A drive with a bad track

Pinion's own floppy drive writes track 1 on top of track 0. Track 0 holds the boot sector, the FATs and the directory, so a normal disk destroys itself as soon as a file reaches track 1.

`--bad-track 1` marks track 1's 36 clusters bad in both FATs. No system will put a file there, and Locket never writes or reads it. The disk then holds 1,439,232 bytes instead of 1,457,664.

A disk with no bad track is the default.

## The same bytes as mtools

With `--mtools`, Locket writes the boot sector GNU mtools 4.0.49 writes. A disk made with

```sh
./locket make dir -o disk.img --mtools --label NAME --serial 1234ABCD --time 1767225600
```

is then byte for byte the one these make:

```sh
SOURCE_DATE_EPOCH=1767225600 TZ=UTC mformat -C -f 1440 -N 1234abcd -v NAME -i disk.img ::
SOURCE_DATE_EPOCH=1767225600 TZ=UTC mcopy -i disk.img dir/FILE ::FILE   # each file, in name order
```

The tests check this on random folders when mtools 4.0.49 is installed. Another version of mtools writes its own version into the boot sector.

## Use the library

Copy `locket.h` and `locket.c` into your project. They are freestanding C11 and need only `<stdint.h>` and `<stddef.h>`.

```c
#include "locket.h"

static uint8_t disk[LKT_BYTES];

int pack(const uint8_t *game, uint32_t game_size, const uint8_t *data, uint32_t data_size)
{
    lkt_file files[] = {
        {"GAME.EXE", game, game_size, 1767225600},
        {"GAME.DAT", data, data_size, 1767225600},
    };
    lkt_options o = {.label = "MYGAME", .serial = 0x1234abcd, .time = 1767225600};
    o.bad[1] = 1;                       /* only for a drive that can't use track 1 */
    return lkt_make(disk, files, 2, &o);
}
```

| Call | What it does |
|---|---|
| `lkt_make(disk, files, n, options)` | Writes the disk, `LKT_BYTES` long: the files in the order given. Returns `LKT_OK`, or an error such as `LKT_FULL` or `LKT_NAME`. |
| `lkt_read(disk, d)` | Reads the label, serial, root entries, chains and cluster counts into `d`, checking every chain. Reads only the first `LKT_SYSTEM` sectors. Returns `LKT_OK`, or an error with `d->at` where it was found. |
| `lkt_next(disk, c)` | Cluster `c`'s FAT entry: the next in its chain, 0xff8 and up at the end, 0xff7 bad, 0 free. |
| `lkt_offset(c)` | The byte where cluster `c` starts. |
| `lkt_error(code)` | A sentence for an error. |
| `lkt_sha256(data, n, out)` | SHA-256. |

### Size

| | GCC 16.2 | Clang 22.1 |
|---|---:|---:|
| Code | 3,298 | 4,103 |
| Read-only data | 1,133 | 1,163 |
| **Total bytes** | **4,431** | **5,266** |

`locket.c` built for x86-64 with `-Os -ffreestanding -fno-asynchronous-unwind-tables`. It makes no calls outside itself.

## Run the tests

```sh
CC=clang python3 test.py
```

This builds the command and the library's checks with AddressSanitizer and UndefinedBehaviorSanitizer, in about 15 seconds. It checks:

- **Freestanding:** `locket.c` compiles with `-ffreestanding -nostdlib` and needs no outside symbol.
- **The library's promises,** in `tests/api.c`: SHA-256 at every length up to 300 bytes, every refusal, and every kind of damage the reader must find.
- **The reference:** for 60 random folders, with and without labels, bad tracks and mtools' boot sector, the C command makes the same disk and manifest as `locket.py`, and each disk checks against its manifest, whole and as a device.
- **Damage:** a changed byte in a file, a FAT or the boot code fails the check; one in a free cluster, a file's slack or a bad track fails only the whole image's. Hundreds of random changes to the system sectors never crash it.
- **The edges:** full disks with and without bad tracks, a byte too many, the root's 224 entries, bad names, a folder inside, default times and serials, and `SOURCE_DATE_EPOCH`.
- **Other tools,** where installed: the same bytes as mtools 4.0.49's `mformat` and `mcopy`, `mtype` reads every file back, and `fsck.fat` calls every disk clean.
- **The same disks as ever:** a digest of fixed disks in both boot sectors.

`python3 test.py --bless` rewrites the digest, for a change that is meant to change the disks. That needs a new format version ([FORMAT.md](FORMAT.md)).

`locket.py` is the Python reference the tests hold the C to. Python is needed only for the tests and the reference.

`tests/parity.py` checks Locket against the tool it was taken from, when that is present. Point `LOCKET_SOURCE` (or the first argument) at a checkout of Pinion, and it makes Pinion's disks both ways, with Pinion's `tools/pinion disk image` and with Locket in Pinion's profile: what Pinion ships, and folders at the edges of its track 1. Every disk must be the same bytes, with the same bytes used and free. Without the checkout, it skips.

## Contributing and security

Bug reports and fixes are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) says how to make a change and what CI runs. Report a suspected vulnerability privately, as [SECURITY.md](SECURITY.md) describes, not in a public issue.

## License

MIT. See [LICENSE](LICENSE).
