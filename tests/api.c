/* The library's promises, called directly: SHA-256 against what test.py
   computes, every refusal of slv_make, and slv_read on damaged disks.
   Prints "sha N HEX" lines for test.py to check, then "ok" or a failure. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../sleeve.h"

static int bad;

static void expect(int got, int want, const char *what)
{
    if (got != want) {
        printf("FAIL %s: got %d (%s), want %d (%s)\n", what, got, slv_error(got), want, slv_error(want));
        bad = 1;
    }
}

static unsigned get12(const uint8_t *d, unsigned c)
{
    return slv_next(d, c);
}

/* Sets cluster c's entry in both FATs. */
static void set12(uint8_t *d, unsigned c, unsigned v)
{
    int f;
    for (f = 0; f < 2; f++) {
        uint8_t *p = d + (1 + 9 * f) * 512 + c * 3 / 2;
        unsigned w = p[0] | p[1] << 8;
        w = c & 1 ? (w & 0x000f) | v << 4 : (w & 0xf000) | v;
        p[0] = (uint8_t)w, p[1] = (uint8_t)(w >> 8);
    }
}

int main(void)
{
    static uint8_t buf[SLV_BYTES], disk[SLV_BYTES], copy[SLV_BYTES];
    uint8_t h[32];
    slv_options o;
    slv_disk d;
    slv_file f[3];
    unsigned i, j;

    for (i = 0; i < sizeof buf; i++)
        buf[i] = (uint8_t)(i * 7 + (i >> 8));
    for (i = 0; i <= 300; i++) {
        slv_sha256(buf, i, h);
        printf("sha %u ", i);
        for (j = 0; j < 32; j++)
            printf("%02x", h[j]);
        printf("\n");
    }
    slv_sha256(buf, 100000, h);
    printf("sha %u ", 100000u);
    for (j = 0; j < 32; j++)
        printf("%02x", h[j]);
    printf("\n");

    memset(&o, 0, sizeof o);
    f[0] = (slv_file){"A.BIN", buf, 1000, 0};
    f[1] = (slv_file){"B", buf, 0, 0};
    f[2] = (slv_file){"C.TXT", buf, 513, 0};
    expect(slv_make(disk, f, 3, &o), SLV_OK, "three files");
    expect(slv_read(disk, &d), SLV_OK, "read three files");
    expect(d.n, 3, "entries");
    expect(d.used, 4, "used");
    expect(d.free, 2847 - 4, "free");
    expect(d.entry[0].first, 2, "first cluster");
    expect(d.entry[1].first, 0, "an empty file's cluster");
    expect(d.entry[2].first, 4, "the next file's cluster");

    f[1].name = "a.bin";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "lower case");
    f[1].name = "TOOLONGNAME";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "nine letters");
    f[1].name = "A.LONG";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "four-letter extension");
    f[1].name = ".BIN";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "no base");
    f[1].name = "A.";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "empty extension");
    f[1].name = "A B";
    expect(slv_make(disk, f, 3, &o), SLV_NAME, "a space");
    f[1].name = "A.BIN";
    expect(slv_make(disk, f, 3, &o), SLV_SAME, "two names");
    f[1].name = "B";
    expect(slv_make(disk, f, -1, &o), SLV_MANY, "fewer than none");
    expect(slv_make(disk, f, 225, &o), SLV_MANY, "225 files");
    f[0].size = SLV_BYTES + 1;
    expect(slv_make(disk, f, 3, &o), SLV_FULL, "larger than the disk");
    f[0].size = 2847 * 512;
    expect(slv_make(disk, f, 1, &o), SLV_OK, "the whole disk");
    f[0].size = 2847 * 512 + 1;
    expect(slv_make(disk, f, 1, &o), SLV_FULL, "a byte over");
    o.bad[1] = 1;
    f[0].size = 2811 * 512;
    expect(slv_make(disk, f, 1, &o), SLV_OK, "the whole disk but track 1");
    expect(slv_read(disk, &d), SLV_OK, "read it");
    expect(d.bad, 36, "bad clusters");
    expect(d.free, 0, "nothing free");
    f[0].size = 2811 * 512 + 1;
    expect(slv_make(disk, f, 1, &o), SLV_FULL, "a byte over, but track 1");
    o.bad[0] = 1;
    expect(slv_make(disk, f, 1, &o), SLV_TRACK, "track 0");
    o.bad[0] = 0;
    o.label = "";
    expect(slv_make(disk, f, 0, &o), SLV_LABEL, "an empty label");
    o.label = " LEADING";
    expect(slv_make(disk, f, 0, &o), SLV_LABEL, "a leading space");
    o.label = "TWELVE CHARS";
    expect(slv_make(disk, f, 0, &o), SLV_LABEL, "twelve characters");
    o.label = "MY GAME";
    f[0].size = 1000;
    expect(slv_make(disk, f, 3, &o), SLV_OK, "a label with a space");
    expect(slv_read(disk, &d), SLV_OK, "read the label");
    expect(strcmp(d.label, "MY GAME"), 0, "the label");

    /* Damage, each kind on a fresh copy. */
    memcpy(copy, disk, SLV_BYTES);
    copy[12] = 1;
    expect(slv_read(copy, &d), SLV_LAYOUT, "512 bytes a sector");
    memcpy(copy, disk, SLV_BYTES);
    copy[511] = 0;
    expect(slv_read(copy, &d), SLV_LAYOUT, "no signature");
    memcpy(copy, disk, SLV_BYTES);
    copy[512 * 10 + 7] ^= 1;
    expect(slv_read(copy, &d), SLV_FATS, "FATs differ");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 2000, 0xfff);
    expect(slv_read(copy, &d), SLV_LOST, "a lost cluster");
    expect((int)d.at, 2000, "where it was lost");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 2000, 0x001);
    expect(slv_read(copy, &d), SLV_ENTRY, "entry 1");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 2000, 0xb40);
    expect(slv_read(copy, &d), SLV_ENTRY, "a cluster past the end");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 3, 2);
    expect(slv_read(copy, &d), SLV_CHAIN, "a loop");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 3, 0);
    expect(slv_read(copy, &d), SLV_CHAIN, "a chain into a free cluster");
    memcpy(copy, disk, SLV_BYTES);
    set12(copy, 2, 0xfff);
    expect(slv_read(copy, &d), SLV_LENGTH, "a chain cut short");
    memcpy(copy, disk, SLV_BYTES);
    copy[19 * 512 + 32 * 3 + 26] = 2;          /* C.TXT starts in A.BIN's chain */
    expect(slv_read(copy, &d), SLV_CHAIN, "two files, one chain");
    memcpy(copy, disk, SLV_BYTES);
    copy[19 * 512 + 32 * 1 + 28] = 0x10;       /* A.BIN says 16 bytes */
    copy[19 * 512 + 32 * 1 + 29] = 0;
    expect(slv_read(copy, &d), SLV_LENGTH, "a size too small for its chain");
    expect(get12(disk, 0), 0xff0, "the media entry");

    /* Every byte of the system sectors, damaged in turn, is read without harm. */
    for (i = 0; i < SLV_SYSTEM * SLV_SECTOR; i++) {
        memcpy(copy, disk, SLV_SYSTEM * SLV_SECTOR);
        copy[i] ^= (uint8_t)(0x5a + i);
        (void)slv_read(copy, &d);
        if (d.n > SLV_ENTRIES)
            printf("FAIL entries at byte %u\n", i), bad = 1;
    }
    puts(bad ? "FAIL" : "ok");
    return bad;
}
