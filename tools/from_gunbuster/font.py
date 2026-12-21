"""The dialogue font (GRP file 0) and the proportional-width English letters.

GRP/0000: u32 count (4416), then count u32 offsets (from the file start) of glyphs, each packed with
tools/lz.py: a 22x22 cell, 4 bits per pixel (low nibble = left pixel), 11 bytes per row. Half-width (ASCII)
code c is glyph c + 0x31C (FUN_001f93c0).

build(font) -> (new font bytes, widths): every ASCII glyph 0x21-0x7E shifted left so its ink starts at
column LEFT; widths[c] = LEFT + ink width + GAP (space: SPACE). Other codes keep 12 (the game's own advance).
widths are what the program patch (tools/elfpatch.py) puts in its table, and what tools/fit.py measures.

  python -X utf8 -I tools/font.py      -> tools/widths.json + work/build/font_preview.png (needs Pillow: run without -I)
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lz  # noqa: E402

ROOT = os.path.dirname(HERE)
CELL, ROWB, BASE = 22, 11, 0x31C
LEFT, GAP, SPACE = 1, 2, 7


def unpack(g):
    return [[(g[y * ROWB + x // 2] >> (4 * (x & 1))) & 15 for x in range(CELL)] for y in range(CELL)]


def pack(px):
    out = bytearray(CELL * ROWB)
    for y in range(CELL):
        for x in range(CELL):
            out[y * ROWB + x // 2] |= (px[y][x] & 15) << (4 * (x & 1))
    return bytes(out)


def glyphs(font):
    n = struct.unpack_from("<I", font, 0)[0]
    offs = struct.unpack_from("<%dI" % n, font, 4)
    return n, offs


def build(font):
    n, offs = glyphs(font)
    widths = [12] * 256
    widths[0x20] = SPACE
    new = {}
    for c in range(0x21, 0x7F):
        g, _ = lz.decompress(font, offs[c + BASE])
        px = unpack(g)
        cols = [x for x in range(CELL) if any(px[y][x] for y in range(CELL))]
        if not cols:
            continue
        lo, hi = cols[0], cols[-1]
        shift = lo - LEFT
        px2 = [[(row[x + shift] if 0 <= x + shift < CELL else 0) for x in range(CELL)] for row in px]
        widths[c] = LEFT + (hi - lo + 1) + GAP
        if shift:
            new[c + BASE] = lz.compress(pack(px2))
    for i in set(range(n)) - set(new):          # any glyph our compressor packs smaller: take it
        g, end = lz.decompress(font, offs[i])
        c2 = lz.compress(g)
        if len(c2) < end - offs[i]:
            new[i] = c2
    # rebuild: same order, glyph blobs 4-aligned as before? keep each original blob unless replaced
    ends = sorted(set(offs)) + [len(font)]
    nxt = {o: ends[ends.index(o) + 1] for o in set(offs)}
    head = bytearray(font[:4 + 4 * n])
    body = bytearray()
    start = len(head)
    first_blob = min(offs)
    head += font[start:first_blob]          # anything between the table and the first glyph
    placed = {}
    for i in range(n):
        o = offs[i]
        if i in new:
            blob = new[i]
        elif o in placed:
            struct.pack_into("<I", head, 4 + 4 * i, placed[o]); continue
        else:
            blob = font[o:nxt[o]]
        pos = len(head) + len(body)
        body += blob
        struct.pack_into("<I", head, 4 + 4 * i, pos)
        if i not in new:
            placed[o] = pos
    return bytes(head + body), widths


def main():
    font = open(os.path.join(ROOT, "work", "unpacked", "GRP", "0000.bin"), "rb").read()
    new, widths = build(font)
    print("font %d -> %d bytes" % (len(font), len(new)))
    json.dump(widths, open(os.path.join(HERE, "widths.json"), "w"))
    print("widths:", "".join("%s%d " % (chr(c), widths[c]) for c in range(0x21, 0x7F)))
    try:
        from PIL import Image
    except ImportError:
        return
    text = "Kimiko, aren't you entering any of the events today? Everyone's way out of my league."
    n, offs = glyphs(new)
    img = Image.new("L", (1400, 30), 0)
    x = 4
    for ch in text:
        c = ord(ch)
        if c != 0x20:
            g, _ = lz.decompress(new, offs[c + BASE])
            px = unpack(g)
            for y in range(CELL):
                for xx in range(CELL):
                    if px[y][xx] and x + xx < 1400:
                        img.putpixel((x + xx, y + 4), px[y][xx] * 17)
        x += widths[c]
    os.makedirs(os.path.join(ROOT, "work", "build"), exist_ok=True)
    img.save(os.path.join(ROOT, "work", "build", "font_preview.png"))
    print("preview width", x, "px (fixed 12 px:", 4 + 12 * len(text), ")")


if __name__ == "__main__":
    main()
