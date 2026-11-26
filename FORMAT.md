# The disk and the manifest

Sleeve writes one kind of disk, the 3.5-inch 1.44 MB floppy with a FAT12 file system, and describes it in a plain-text manifest. Both are frozen as version 1: a change that writes other bytes for the same folder and options needs a new version.

## The disk

1,474,560 bytes: 80 tracks of 2 sides of 18 sectors, each 512 bytes. Here a **track** means both sides, 36 sectors, as a floppy drive moves its heads: track *t* is sectors 36*t* to 36*t* + 35.

| Sectors | What |
|---|---|
| 0 | The boot sector |
| 1 to 9 | The first FAT |
| 10 to 18 | The second FAT, a copy of the first |
| 19 to 32 | The root directory: 224 entries of 32 bytes |
| 33 to 2879 | Clusters 2 to 2848, one sector each |

Sectors 0 to 32 are the **system sectors**, all on track 0. Cluster *c* starts at byte (31 + *c*) × 512. Track *t*, for *t* from 1 to 79, is clusters 36*t* − 31 to 36*t* + 4: track 1 is clusters 5 to 40.

All numbers are little-endian. Every byte not named below is zero, including the unused part of each file's last cluster and every free cluster.

### The boot sector

| Offset | Bytes | Value |
|---|---|---|
| 0 | 3 | `EB 3C 90`: a jump to offset 0x3E |
| 3 | 8 | The OEM name: `SLEEVE  `, or `MTOO4049` with mtools' boot sector |
| 11 | 2 | 512 bytes a sector |
| 13 | 1 | 1 sector a cluster |
| 14 | 2 | 1 reserved sector |
| 16 | 1 | 2 FATs |
| 17 | 2 | 224 root entries |
| 19 | 2 | 2,880 sectors |
| 21 | 1 | `F0`: the media byte |
| 22 | 2 | 9 sectors a FAT |
| 24 | 2 | 18 sectors a track side |
| 26 | 2 | 2 heads |
| 28 | 8 | 0: no hidden sectors, no 32-bit count |
| 36 | 2 | 0: drive 0 |
| 38 | 1 | `29`: the next three fields follow |
| 39 | 4 | The serial |
| 43 | 11 | The label, space-padded, or `NO NAME    ` |
| 54 | 8 | `FAT12   ` |
| 62 | | The boot code |
| 510 | 2 | `55 AA` |

**Sleeve's boot code** (the default) prints "This disk does not start a computer." and "Take it out and press a key.", waits for a key, and calls interrupt 19h so the BIOS tries the next device. It is 35 bytes, then the message and a zero, as `sleeve.c` lists them.

**mtools' boot code** (`--mtools`) is the 47 bytes GNU mtools 4.0.49's `mformat` writes: it copies itself to 0x8000 and loads the first hard disk's boot sector in its place. With it come the 16-byte partition entry `mformat` writes at offset 446, `80 00 01 00 01 01 12 4F 00 00 00 00 40 0B 00 00`, which describes the floppy itself. This is how a disk made by Sleeve can be the same bytes as one made by `mformat` and `mcopy`.

### The FATs

Each cluster has a 12-bit entry. Cluster *c*'s is at byte *c* × 3 / 2 of the FAT: the low 12 bits of the 16-bit word there for an even *c*, the high 12 bits for an odd one.

| Entry | Means |
|---|---|
| `000` | Free |
| `002` to `B20` | The next cluster of the chain |
| `FF7` | Bad: no file may use it |
| `FFF` | The chain's last cluster (`FF8` to `FFF` are read as the last) |

Entries 0 and 1 are `FF0` and `FFF`. Entries past cluster 2848 are zero.

**A bad track.** With `--bad-track T`, every cluster of track *T* is marked `FF7` in both FATs, so no system writes a file there. Sleeve then never writes those sectors: they stay zero in the image, and a disk read as a device is never read there either. This is for a drive that cannot use a track. Pinion's drive writes track 1 on top of track 0, which holds the system sectors, so Pinion's disks mark track 1 bad.

### Where files go

Files are written in the order given, which for `sleeve make` is their names sorted by byte. Each takes the lowest free clusters, in order, skipping bad ones, so a file runs on unbroken except across a bad track. An empty file has no cluster.

### The root directory

The label's entry comes first, if there is a label, then one entry for each file. Every entry holds:

| Offset | Bytes | Value |
|---|---|---|
| 0 | 11 | The name, 8 then 3, each space-padded |
| 11 | 1 | `20` for a file, `08` for the label |
| 12 | 2 | 0 |
| 14 | 2 | The time, as at 22 |
| 16 | 2 | The date, as at 24 |
| 18 | 2 | The date, as at 24 |
| 20 | 2 | 0 |
| 22 | 2 | The time: hour × 2048 + minute × 32 + second / 2 |
| 24 | 2 | The date: (year − 1980) × 512 + month × 32 + day |
| 26 | 2 | The first cluster, or 0 |
| 28 | 4 | The size in bytes, 0 for the label |

Times are UTC, held to 1980-01-01 00:00:00 and 2107-12-31 23:59:58.

**Names** are upper-case 8.3: one to eight characters, then optionally a dot and one to three more. A character is `A` to `Z`, `0` to `9`, or one of ``! # $ % & ( ) - @ ^ _ ` { } ~``. DOS also allows `'`, but mtools gives such a name a long-name entry, so Sleeve refuses it. A **label** is one to eleven of the same characters, and spaces after the first. At most 224 entries, the label's included.

## The manifest

`sleeve make -m` writes it, and `sleeve list` prints it from a disk. One line a fact, in this order, fields separated by one space:

```
sleeve 1
disk 1474560 056dbcb8c3fb3d3bde81a5fe922e907dea4b4edb71cf789cbc6ec4ea525bea65
system 6476711e1fe31ae3544970fedb3debd85de8492708392a369b12c397671a5606
label PINION
serial 50494E49
bad 36 5-40
file A.BIN 3000 6 2-4,41-43 c33c5c3cfcd465846ad5f9f3d3e475fb7f7772108738a9432cf895631e4999e9
file B.DAT 512 1 44 5853ec7a40658dd715ffad4762fe04a0c06bdbf1e06e7a8e574d0c30f6e57d1a
file EMPTY 0 0 - e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
used 3584 7
free 1435648 2804
```

| Line | Fields |
|---|---|
| `sleeve 1` | The manifest's version |
| `disk` | The disk's size, and the SHA-256 of all of it, or `-` when it was read as a device |
| `system` | The SHA-256 of the system sectors: boot sector, FATs and root, so every name, date, size and chain |
| `label` | The label, or `-`. It may hold spaces, so it is the rest of the line |
| `serial` | The serial, as eight upper-case hex digits |
| `bad` | How many clusters are marked bad, and which, as runs, or `-` |
| `file` | Its name, size in bytes, clusters, the clusters as runs (or `-`), and the SHA-256 of its bytes |
| `dir` | As `file`, for a directory in the root, which Sleeve never writes, sized and hashed as its whole clusters |
| `used` | Bytes and clusters that files hold |
| `free` | Bytes and clusters free |

Runs are cluster numbers in chain order, a run of consecutive ones written `first-last`, separated by commas. `file` lines are in directory order. Hashes are lower-case hex.

## Reading a disk back

`sleeve check DISK MANIFEST` makes the manifest of `DISK` and compares it with `MANIFEST` line by line. It passes only when every line is the same, and says the first that is not. Before that, the reader checks the disk itself, and refuses one where:

- the boot sector is not the 1.44 MB layout above, or lacks `55 AA`;
- the two FATs differ, or entry 0 is not `FF0`;
- a FAT entry is 1, or names a cluster past 2848 below `FF8`;
- a chain runs into a free or bad cluster, past the end, into itself, or into another file's;
- a file's chain is not exactly as long as its size needs;
- a cluster is in use but in no file's chain.

How `DISK` is read decides what is compared:

- **An image file** is read whole, and its `disk` hash must match too, so every byte is checked.
- **A device, or an image with `--as-device`,** is read only where it matters: the system sectors, then each file's clusters. Its `disk` line has `-` for the hash and is compared by size alone. Free clusters, slack and bad tracks are never read.
- **A folder**, such as a mounted floppy, can show only its files: each `file` line's name, size and hash must match one file there, and there must be no other.
