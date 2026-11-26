#ifndef SLEEVE_H
#define SLEEVE_H
#include <stddef.h>
#include <stdint.h>

/* Sleeve: files in, a 1.44 MB FAT12 floppy image out, and the image read
   back. Freestanding C11: no C library, no allocation, no static state.
   FORMAT.md describes the disk it writes and the manifest. */

#define SLV_BYTES 1474560u   /* the disk: 2,880 sectors of 512 bytes */
#define SLV_SECTOR 512u      /* a sector, and a cluster */
#define SLV_SYSTEM 33u       /* sectors before cluster 2: boot sector, two FATs, root */
#define SLV_LAST 2848u       /* clusters run from 2 to 2848 */
#define SLV_TRACKS 80u       /* a track is a cylinder: 36 sectors, both sides */
#define SLV_ENTRIES 224u     /* entries in the root directory, the label's included */

typedef struct {
    const char *name;        /* upper-case 8.3, such as "GAME.EXE" */
    const uint8_t *data;
    uint32_t size;
    int64_t time;            /* Unix seconds, read as UTC */
} slv_file;

typedef struct {
    const char *label;       /* up to 11 characters, or 0 for none */
    uint32_t serial;
    int64_t time;            /* the label's time */
    uint8_t bad[SLV_TRACKS]; /* nonzero: track t, 1 to 79, is marked bad and left alone */
    int mtools;              /* 1: the boot sector GNU mtools 4.0.49's mformat writes */
} slv_options;

typedef struct {
    char name[13];           /* "NAME.EXT" */
    uint8_t attr;            /* 0x10 for a directory */
    uint32_t size;
    uint16_t first;          /* first cluster, 0 for an empty file */
    uint16_t clusters;       /* length of its chain */
} slv_entry;

typedef struct {
    char label[12];          /* "" for none */
    uint32_t serial;
    uint16_t used, free, bad;            /* clusters */
    uint16_t n;
    slv_entry entry[SLV_ENTRIES];
    uint32_t at;             /* after an error: the cluster or entry it was found at */
} slv_disk;

enum {
    SLV_OK,
    SLV_NAME,      /* a file name that is not upper-case 8.3 */
    SLV_SAME,      /* two files with one name */
    SLV_MANY,      /* more files than the root holds */
    SLV_FULL,      /* more clusters than are free */
    SLV_LABEL,     /* a label that is not 1 to 11 legal characters */
    SLV_TRACK,     /* a bad track outside 1 to 79 */
    SLV_LAYOUT,    /* not the 1.44 MB FAT12 layout */
    SLV_FATS,      /* the two FATs differ */
    SLV_ENTRY,     /* a FAT entry no FAT12 disk holds */
    SLV_CHAIN,     /* a broken, looped or shared cluster chain */
    SLV_LENGTH,    /* a chain the wrong length for its file's size */
    SLV_LOST       /* a cluster in use by no file */
};

/* Writes the disk, SLV_BYTES long: the files, in the order given, each in
   the first free clusters, past any bad track. Returns SLV_OK or an error. */
int slv_make(uint8_t *disk, const slv_file *files, int n, const slv_options *o);

/* Reads the layout from the first SLV_SYSTEM sectors, which is all it
   reads: the label, the serial, the root's entries and their chains, and
   the clusters used, free and bad. Checks every chain. Returns SLV_OK or
   an error, with d->at where it was found. */
int slv_read(const uint8_t *disk, slv_disk *d);

/* The FAT entry of a cluster: the next in its chain, 0xff8 and up at the
   end, 0xff7 bad, 0 free. */
unsigned slv_next(const uint8_t *disk, unsigned cluster);

/* The byte where a cluster starts. */
uint32_t slv_offset(unsigned cluster);

const char *slv_error(int code);

void slv_sha256(const void *data, size_t n, uint8_t out[32]);
#endif
