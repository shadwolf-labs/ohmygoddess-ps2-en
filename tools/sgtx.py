"""SGTX pictures (GRP archive): "SGTX", u16 w, u16 h, palette (256 or 16 x RGBA, alpha 0-0x80 = PS2 0-100%),
then w*h 8-bit pixels (or 4-bit, low nibble first). 256-colour palettes are stored in the PS2's CSM1 order.

  decode(b) -> PIL RGBA image          (alpha scaled to 0-255)
  encode(img, like) -> bytes           (same size/depth as the original 'like'; quantised to its colours count)
  python tools/sgtx.py NAME... OUTDIR  (from work/unpacked/GRP; PNGs)
"""
import os
import struct
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pk  # noqa: E402


def csm1(i):
    return (i & 0xE7) | ((i & 8) << 1) | ((i & 16) >> 1)


def info(b):
    if b[:4] == b"PKv0":
        b = pk.decompress(b)
    if b[:4] != b"SGTX":
        return None
    w, h = struct.unpack_from("<HH", b, 4)
    rest = len(b) - 8
    if rest == 1024 + w * h:
        return b, w, h, 8
    if rest == 64 + w * h // 2:
        return b, w, h, 4
    return None


def palette(b, bpp):
    n = 256 if bpp == 8 else 16
    raw = [tuple(b[8 + 4 * i:12 + 4 * i]) for i in range(n)]
    if bpp == 8:
        raw = [raw[csm1(i)] for i in range(n)]
    return [(r, g, bl, min(255, a * 255 // 0x80)) for r, g, bl, a in raw]


def decode(b):
    b, w, h, bpp = info(b)
    pal = palette(b, bpp)
    off = 8 + (1024 if bpp == 8 else 64)
    if bpp == 8:
        px = b[off:off + w * h]
    else:
        px = bytearray()
        for c in b[off:off + w * h // 2]:
            px += bytes((c & 15, c >> 4))
    im = Image.new("RGBA", (w, h))
    im.putdata([pal[p] for p in px])
    return im


def encode(img, like):
    """img (RGBA, same size as 'like') -> SGTX bytes with a new palette of the same depth."""
    b, w, h, bpp = info(like)
    img = img.convert("RGBA")
    assert img.size == (w, h), (img.size, (w, h))
    n = 256 if bpp == 8 else 16
    q = img.quantize(colors=n, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal = q.getpalette("RGBA")[:4 * n]
    pal += [0] * (4 * n - len(pal))
    cols = [tuple(pal[4 * i:4 * i + 4]) for i in range(n)]
    cols = [(r, g, bl, (a * 0x80 + 127) // 255) for r, g, bl, a in cols]
    if bpp == 8:
        stored = [cols[csm1(i)] for i in range(n)]   # csm1 is its own inverse
    else:
        stored = cols
    out = bytearray(b[:8])
    for c in stored:
        out += bytes(c)
    px = q.tobytes()
    if bpp == 8:
        out += px
    else:
        out += bytes((px[i] & 15) | ((px[i + 1] & 15) << 4) for i in range(0, len(px), 2))
    return bytes(out)


def main(argv):
    *names, outdir = argv
    os.makedirs(outdir, exist_ok=True)
    for n in names:
        b = open(os.path.join(HERE, "..", "work", "unpacked", "GRP", n), "rb").read()
        if info(b):
            decode(b).save(os.path.join(outdir, n + ".png"))


if __name__ == "__main__":
    main(sys.argv[1:])
