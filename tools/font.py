"""The dialogue font (GRP ZENFONTF) and the proportional-width English letters. See NOTES.md "Font".

ZENFONTF: u32 count (4416), then count u32 offsets of glyphs, each packed with tools/lz.py (the older SHADE
LZ, FUN_001c86f0): a 22x22 cell, 4 bits per pixel (low nibble = left pixel), 11 bytes per row.
Single-byte code c is glyph c + 0x31C (FUN_001c8918); bytes 0xA0-0xDF (half-width kana) are first lowered
by 0x22 by the renderer, so byte 0xA1 -> glyph 0x7F + 0x31C.

The renderer reads '!' and "'" (and ; # < > | ^) as control codes, so English '!' and "'" are written as
the bytes in ALIAS (half-width kana slots the game's text never uses); their glyphs are copies of the ASCII ones.

build(font) -> (new font bytes, widths): ASCII ink moved to column LEFT; widths[byte] in pixels
(LEFT + ink + GAP; space SPACE; others 12 = the game's old advance). tools/elfpatch.py puts 2 x widths into
the program's table; tools/fit.py measures with them.

  python -X utf8 tools/font.py      -> tools/widths.json + work/build/font_preview.png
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
LEFT, GAP, SPACE = 1, 1, 7
ALIAS = {"!": 0xA1, "'": 0xA2}          # English character -> byte written in the game text
BLOCK = 0xA3                             # a solid 22x22 block (another unused half-width kana slot): the black
                                         # box behind voice subtitles (tools/voicesubs.py), stretched to the row


def glyph_index(byte):
    return (byte - 0x22 if 0xA0 <= byte <= 0xDF else byte) + BASE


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
    return n, struct.unpack_from("<%dI" % n, font, 4)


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
        blob = lz.compress(pack(px2))
        if shift:
            new[c + BASE] = blob
        for ch, byte in ALIAS.items():
            if ord(ch) == c:
                new[glyph_index(byte)] = blob
                widths[byte] = widths[c]
    new[glyph_index(BLOCK)] = lz.compress(pack([[15] * CELL for _ in range(CELL)]))
    widths[BLOCK] = CELL
    # rebuild with offsets: unchanged glyphs keep their bytes (shared offsets stay shared)
    ends = sorted(set(offs)) + [len(font)]
    nxt = {o: ends[ends.index(o) + 1] for o in set(offs)}
    head = bytearray(font[:4 + 4 * n])
    head += font[len(head):min(offs)]
    body = bytearray()
    placed = {}
    for i in range(n):
        o = offs[i]
        if i not in new and o in placed:
            struct.pack_into("<I", head, 4 + 4 * i, placed[o])
            continue
        blob = new[i] if i in new else font[o:nxt[o]]
        pos = len(head) + len(body)
        body += blob
        struct.pack_into("<I", head, 4 + 4 * i, pos)
        if i not in new:
            placed[o] = pos
    return bytes(head + body), widths


def encode(text):
    """English (plain ASCII) -> game bytes ('!' and "'" through ALIAS)."""
    return bytes(ALIAS.get(ch, ord(ch)) if ch in ALIAS else ord(ch) for ch in text)


def main():
    font = open(os.path.join(ROOT, "work", "unpacked", "GRP", "ZENFONTF"), "rb").read()
    new, widths = build(font)
    print("font %d -> %d bytes" % (len(font), len(new)))
    json.dump(widths, open(os.path.join(HERE, "widths.json"), "w"))
    print("widths:", "".join("%s%d " % (chr(c), widths[c]) for c in range(0x21, 0x7F)))
    from PIL import Image
    text = "Hello there! You're in trouble, aren't you? Keiichi, Belldandy, Urd and Skuld."
    n, offs = glyphs(new)
    img = Image.new("L", (1000, 30), 0)
    x = 4
    for b in encode(text):
        if b != 0x20:
            g, _ = lz.decompress(new, offs[glyph_index(b)])
            px = unpack(g)
            for y in range(CELL):
                for xx in range(CELL):
                    if px[y][xx] and x + xx < 1000:
                        img.putpixel((x + xx, y + 4), px[y][xx] * 17)
        x += widths[b]
    os.makedirs(os.path.join(ROOT, "work", "build"), exist_ok=True)
    img.save(os.path.join(ROOT, "work", "build", "font_preview.png"))
    print("preview width", x, "px (fixed 11.5 px:", int(4 + 11.5 * len(text)), ")")


if __name__ == "__main__":
    main()
