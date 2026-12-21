"""Pictures: the game's textures (GRP archive) and our English versions. Formats: NOTES.md "Pictures".

SHTX (66,564 bytes, unpacked): "SHTX", 256-colour palette (RGBA, stored in the PS2's CSM1 order: entries
8-15 and 16-23 of every 32 swapped), then 256 x 256 one-byte pixels. Alpha 0-255 (opaque 255).
WL01 (stored as is, NOT inside the archive compression): "WL01", u8 tiles across (3), u8 down (2), 2 bytes,
then one compressed SHTX per tile (tools/lz.py), left to right, top to bottom: a 768 x 512 picture.

What we change (script/pictures.json):
  cards     GRP 702-742 caption cards: 512 x 128 cut in two (left half = top 128 rows, right = bottom).
  episodes  GRP 38-65 episode title screens (WL01): [small first line, big second line].
  wl_lines  other WL01 pictures: {"0037": [[x0, y0, x1, y1, "text"], ...]}: the Japanese in each box is
            painted out (filled from its surroundings) and the English drawn in it, centred.
  title_credit  added to the title picture (GRP 34) beside the copyright lines.

  python -X utf8 tools/pics.py preview      -> work/pics/en_preview/*.png
build.py calls changed() -> {file index: (old, new)} for the GRP archive (WL01 entries are archive.Packed).
"""
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import archive, lz  # noqa: E402

GRP_DIR = os.path.join(ROOT, "work", "unpacked", "GRP")
GRP_BIN = os.path.join(ROOT, "work", "disc", "GRP.BIN")
TABLE = os.path.join(ROOT, "script", "pictures.json")
SERIF = "C:/Windows/Fonts/cambriab.ttf"
SANS = "C:/Windows/Fonts/arial.ttf"
CARDS = range(702, 743)
TITLE = 34


# ---------------------------------------------------------------- formats
def _swap(p):
    q = p.copy()
    for b in range(0, 256, 32):
        q[b + 8:b + 16] = p[b + 16:b + 24]
        q[b + 16:b + 24] = p[b + 8:b + 16]
    return q


def read(data):
    assert data[:4] == b"SHTX" and len(data) == 66564
    pal = _swap(np.frombuffer(data[4:1028], np.uint8).reshape(256, 4))
    px = np.frombuffer(data[1028:], np.uint8).reshape(256, 256)
    return pal[px]                                   # 256 x 256 x 4 RGBA


def write(rgba):
    """RGBA 256x256 -> SHTX bytes with a new palette (pictures we draw from scratch)."""
    im = Image.fromarray(rgba.astype(np.uint8), "RGBA")
    q = im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal = np.zeros((256, 4), np.uint8)
    p = np.array(q.getpalette(rawmode="RGBA")[:1024], np.uint8).reshape(-1, 4)
    pal[:len(p)] = p
    return b"SHTX" + _swap(pal).tobytes() + np.asarray(q, np.uint8).tobytes()


def write_keep(old, rgba):
    """RGBA 256x256 -> SHTX bytes using the OLD palette: untouched pixels stay exactly the same, changed
    ones take the nearest palette colour."""
    pal = _swap(np.frombuffer(old[4:1028], np.uint8).reshape(256, 4)).astype(np.int32)
    px = np.frombuffer(old[1028:], np.uint8).reshape(256, 256).copy()
    cur = pal[px]
    diff = np.nonzero((cur != rgba.astype(np.int32)).any(2))
    if len(diff[0]):
        want = rgba[diff].astype(np.int32)
        d = ((want[:, None, :] - pal[None, :, :]) ** 2 * np.array([1, 1, 1, 2])).sum(2)
        px[diff] = d.argmin(1).astype(np.uint8)
    return old[:1028] + px.tobytes()


def wl_split(packed):
    assert packed[:4] == b"WL01"
    nx, ny = packed[4], packed[5]
    pos, tiles = 8, []
    for _ in range(nx * ny):
        u, pos = lz.decompress(packed, pos)
        tiles.append(u)
    return packed[:8], nx, ny, tiles


def wl_join(nx, ny, tiles):
    out = np.zeros((ny * 256, nx * 256, 4), np.uint8)
    for k, t in enumerate(tiles):
        y, x = divmod(k, nx)
        out[y * 256:(y + 1) * 256, x * 256:(x + 1) * 256] = read(t)
    return out


def wl_write(head, nx, old_tiles, rgba):
    """Packed WL01: tiles whose pixels changed are re-made with their own palette (write_keep)."""
    out = bytearray(head)
    for k, t in enumerate(old_tiles):
        y, x = divmod(k, nx)
        part = rgba[y * 256:(y + 1) * 256, x * 256:(x + 1) * 256]
        new = t if (read(t) == part).all() else write_keep(t, part)
        out += lz.compress(new)
    out += b"\0"
    return archive.Packed(bytes(out))


def grp_packed(i):
    data = open(GRP_BIN, "rb").read()
    off, size = lz.archive_entries(data)[i]
    return data[off:off + size]


# ---------------------------------------------------------------- lettering
def lettering(w, h, items, font=SERIF, outline=1, shadow=True, scale=1.1, size=None):
    """items: (text, x0, y0, x1, y1, align) - text fitted to the box height (shrunk to its width);
    size: a fixed letter size in pixels instead (same size on several pictures).
    Returns float arrays (white fill 0-1, dark 0-1) of h x w."""
    big = 4
    fill = Image.new("L", (w * big, h * big))
    d = ImageDraw.Draw(fill)
    for text, x0, y0, x1, y1, align in items:
        fixed = size
        size = fixed or int((y1 - y0) * scale)
        while True:
            f = ImageFont.truetype(font, size * big)
            bx = d.textbbox((0, 0), text, font=f)
            if fixed or bx[2] - bx[0] <= (x1 - x0) * big or size <= 8:
                break
            size -= 1
        size = fixed
        tw, th = bx[2] - bx[0], bx[3] - bx[1]
        if align == "left":
            x = x0 * big - bx[0]
        elif align == "right":
            x = x1 * big - tw - bx[0]
        else:
            x = ((x0 + x1) * big - tw) // 2 - bx[0]
        y = ((y0 + y1) * big - th) // 2 - bx[1]
        d.text((x, y), text, font=f, fill=255)
    fill = fill.resize((w, h), Image.LANCZOS)
    f_ = np.asarray(fill, np.float32) / 255
    dark = np.zeros_like(f_)
    if outline:
        dark = np.asarray(fill.filter(ImageFilter.MaxFilter(2 * outline + 1)), np.float32) / 255
    if shadow:
        sh = np.zeros_like(dark)
        sh[2:, 2:] = dark[:-2, :-2]
        sh = np.asarray(Image.fromarray((sh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1)),
                        np.float32) / 255
        dark = np.maximum(dark, sh * 0.8)
    return f_, dark


def over(rgba, fill, dark, colour=255):
    """Put lettering over an RGBA picture (premultiplied mix)."""
    base = rgba.astype(np.float32) / 255
    a_t = np.maximum(fill, dark)
    grey = np.where(a_t > 0, fill / np.maximum(a_t, 1e-6), 0) * colour / 255
    a_b = base[:, :, 3]
    a_o = a_t + a_b * (1 - a_t)
    out = np.zeros_like(base)
    for c in range(3):
        out[:, :, c] = np.where(a_o > 0, (grey * a_t + base[:, :, c] * a_b * (1 - a_t)) / np.maximum(a_o, 1e-6), 0)
    out[:, :, 3] = a_o
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


def paint_out(rgba, box, ring=10):
    """Remove the Japanese lettering inside box (x0, y0, x1, y1): every pixel of the box is refilled from a
    ring of untouched pixels around it (repeated averaging), then given back a little of the original
    grain so the patch is not flat."""
    H, W = rgba.shape[:2]
    x0, y0, x1, y1 = box
    X0, Y0, X1, Y1 = max(0, x0 - ring), max(0, y0 - ring), min(W, x1 + ring), min(H, y1 + ring)
    img = rgba.astype(np.float32)
    r = img[Y0:Y1, X0:X1].copy()
    mask = np.zeros(r.shape[:2], bool)
    mask[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = True
    known = ~mask
    r[mask] = 0
    for _ in range(600):
        acc = np.zeros_like(r); n = np.zeros(r.shape[:2], np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(r, (dy, dx), (0, 1)); k = np.roll(known, (dy, dx), (0, 1))
            acc += sh * k[:, :, None]; n += k
        upd = mask & (n > 0)
        r[upd] = acc[upd] / n[upd][:, None]
        known = known | upd
    for _ in range(30):                                # smooth the fill (keep the ring fixed)
        sm = (np.roll(r, 1, 0) + np.roll(r, -1, 0) + np.roll(r, 1, 1) + np.roll(r, -1, 1)) / 4
        r[mask] = sm[mask]
    img[Y0:Y1, X0:X1] = r
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def ink_lines(rgba, thresh=128, gap=6):
    """Bounding boxes of the lines of lettering (alpha > thresh), top to bottom."""
    a = rgba[:, :, 3] > thresh
    rows = a.any(1)
    out, y = [], 0
    while y < len(rows):
        if rows[y]:
            y0 = y
            while y < len(rows) and (rows[y] or rows[y:y + gap].any()):
                y += 1
            xs = np.nonzero(a[y0:y].any(0))[0]
            out.append((int(xs.min()), y0, int(xs.max()) + 1, y))
        y += 1
    return out


# ---------------------------------------------------------------- pictures
def table():
    return json.load(open(TABLE, encoding="utf8")) if os.path.exists(TABLE) else {}


def card_join(rgba):
    out = np.zeros((128, 512, 4), np.uint8)
    out[:, :256] = rgba[:128]
    out[:, 256:] = rgba[128:]
    return out


def card_split(card):
    out = np.zeros((256, 256, 4), np.uint8)
    out[:128] = card[:, :256]
    out[128:] = card[:, 256:]
    return out


def make_card(old, text, font=SERIF):
    lines = ink_lines(card_join(read(old)), gap=40)
    top, bottom = (lines[0][1], lines[-1][3]) if lines else (40, 100)
    rows = text.split("\n")
    step = (bottom - top) / len(rows)
    items = [(t, 6, int(top + i * step), 506, int(top + (i + 1) * step), "centre") for i, t in enumerate(rows)]
    f, d = lettering(512, 128, items, font=font, outline=1)
    return write(card_split(over(np.zeros((128, 512, 4), np.uint8), f, d)))


def make_warning(old, text):
    """Health warning sheets (GRP 631, 745-749): a 512-wide two-line message cut in two halves of 256, the
    left half's 2 lines above, the right half's 2 lines below (offset differs per sheet). The English is
    drawn 512 wide in the same line positions and cut the same way."""
    rgba = read(old)
    lines = ink_lines(rgba, gap=3)
    if len(lines) != 4:
        raise SystemExit("pics: warning sheet with %d lines, expected 4" % len(lines))
    a1, a2, b1, b2 = sorted(lines, key=lambda l: l[1])
    top, h = a1[1] - 3, a2[3] - a1[1] + 6
    rows = text.split("\n")
    items = [(rows[0], 4, a1[1] - top - 2, 508, a1[3] - top + 2, "centre"),
             (rows[1], 4, a2[1] - top - 2, 508, a2[3] - top + 2, "centre")]
    f, d = lettering(512, h, items, font=BOLD, outline=2, shadow=False, size=24)
    block = over(np.zeros((h, 512, 4), np.uint8), f, d)
    out = np.zeros_like(rgba)
    out[top:top + h, :] = block[:, :256]
    btop = b1[1] - 3
    out[btop:btop + h, :] = block[:, 256:]
    return write(out)


BRUSH = "C:/Windows/Fonts/segoeprb.ttf"


def make_brush(table_n, text):
    """Brush-written kanji (GRP 632-681, Coach's teachings 火→炎 ...): a sprite table (file table_n: u16 640,
    448, u16 0, 0, then 28-byte records u16 0, u16 k, s16 -1, s16 x, y, w, h, u, v, tw, th, u16 0, 0x8080,
    0x8080) and four two-tone sheets; record k is drawn from file table_n + 4 - k. Shown in game on an
    all-white screen (captures/j9), so the four pieces are re-laid as a 2x2 grid of 256x128 covering
    x 64-576, y 96-352, and the English word is drawn big (black ink on white, as the original) across it.
    Returns {file: (old, new)} for the table and the four sheets."""
    tab = open(os.path.join(GRP_DIR, "%04d.bin" % table_n), "rb").read()
    X0, Y0, W, H = 64, 96, 512, 256
    rows = text.split("\n")
    for size in range(260, 28, -4):
        f = ImageFont.truetype(BRUSH, size)
        lh = int(size * 0.92)
        boxes = [f.getbbox(r) for r in rows]
        tw = max(bb[2] - bb[0] for bb in boxes)
        th = lh * (len(rows) - 1) + boxes[-1][3] - boxes[0][1]
        if tw <= W - 40 and th <= H - 24:
            break
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    top = H // 2 - th // 2 - boxes[0][1]
    for i, (r, bb) in enumerate(zip(rows, boxes)):
        d.text((W // 2 - (bb[2] + bb[0]) // 2, top + i * lh), r, font=f, fill=255)
    grow = max(3, size // 14) | 1                   # thicker strokes, like a brush
    ink = np.asarray(im.filter(ImageFilter.MaxFilter(grow))) > 100
    canvas = np.where(ink, 0, 255).astype(np.uint8)
    out = {}
    table = bytearray(tab)
    for i, o in enumerate(range(8, len(tab), 28)):
        n = table_n + 4 - i
        gx, gy = 256 * (i % 2), 128 * (i // 2)
        struct.pack_into("<8h", table, o + 6, X0 + gx, Y0 + gy, 256, 128, 0, 0, 256, 128)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        px = np.zeros((256, 256), np.uint8)
        px[:128, :] = canvas[gy:gy + 128, gx:gx + 256]
        out[n] = (old, old[:1028] + px.tobytes())
    out[table_n] = (tab, bytes(table))
    return out


def make_tiles(old, spec):
    """Sheets of 64x64 tiles (GRP 744 name board, sprite table 752): every listed cell is redrawn from the
    blank cell spec["blank"] (border only, see-through middle) with black letters with a light edge, like the
    original katakana. spec["cells"]: {cell index (row-major, 4 per row): text}; spec["size"]: letter size,
    or {cell: size} via spec["sizes"]."""
    rgba = read(old).copy()
    b = int(spec["blank"])
    blank = rgba[b // 4 * 64:b // 4 * 64 + 64, b % 4 * 64:b % 4 * 64 + 64].copy()
    items = {}
    for key, text in spec["cells"].items():
        c = int(key)
        y, x = c // 4 * 64, c % 4 * 64
        rgba[y:y + 64, x:x + 64] = blank
        size = spec.get("sizes", {}).get(key, spec["size"])
        items.setdefault(size, []).append((text, x + 4, y + 8, x + 60, y + 56, "centre"))
    for size, it in items.items():
        f, d = lettering(256, 256, it, font=BOLD, outline=1, shadow=False, size=size)
        rgba = colour_over(rgba, f, d, (0, 0, 0), (235, 235, 235))
    return write(rgba)


def make_tile_rows(old, table_old, spec):
    """Words built from glyph tiles by a sprite table (GRP 734 + table 750 damage report, 741 + 751 "12,000
    years later"). Records are grouped into lines by their y; each line's English is drawn once (green, dark
    edge, like the original glyphs), cut into slices of at most 256 px stacked in the sheet, and the line's
    records point at those slices; a line's spare records draw an empty 8x8 corner. The record count stays
    the same (the scene script may address records). spec: "lines" [text per line], "height" texture line
    height, "size" letter size, optional "centres" [screen y per line], "colour" / "edge"."""
    recs = []
    for o in range(8, len(table_old), 28):
        recs.append(list(struct.unpack_from("<9h", table_old, o + 6)))
    groups = []
    for i, r in enumerate(recs):
        if groups and recs[groups[-1][0]][1] == r[1]:
            groups[-1].append(i)
        else:
            groups.append([i])
    if len(groups) != len(spec["lines"]):
        raise SystemExit("pics: %d tile lines, spec has %d" % (len(groups), len(spec["lines"])))
    lh, size = spec["height"], spec["size"]
    fg, edge = tuple(spec.get("colour", (0, 255, 0))), tuple(spec.get("edge", (0, 50, 0)))
    font = ImageFont.truetype(spec.get("font", SERIF), size)
    sheet = np.zeros((256, 256, 4), np.uint8)
    sheet[:, :, :3] = 64
    ty = 0
    for g, text in zip(groups, spec["lines"]):
        b = font.getbbox(text)
        w = b[2] - b[0] + 8
        line = np.zeros((lh, w + 256, 4), np.uint8)
        line[:, :, :3] = 64
        f, d = lettering(w, lh, [(text, 0, 0, w, lh, "centre")], font=spec.get("font", SERIF), outline=2,
                         shadow=False, size=size)
        line[:, :w] = colour_over(line[:, :w], f, d, fg, edge)
        xs = [recs[i][0] for i in g] + [recs[i][0] + recs[i][2] for i in g]
        cx = (min(xs) + max(xs)) // 2
        if "centres" in spec:
            cy = spec["centres"][groups.index(g)]
        else:
            cy = recs[g[0]][1] + recs[g[0]][3] // 2
        x0, y0 = cx - w // 2, cy - lh // 2
        nslices = -(-w // 256)
        if nslices > len(g):
            raise SystemExit("pics: line %r needs %d records" % (text, nslices))
        for k, i in enumerate(g):
            r = recs[i]
            if k < nslices:
                sw = min(256, w - 256 * k)
                if ty + lh > 248:
                    raise SystemExit("pics: tile lines do not fit the sheet")
                sheet[ty:ty + lh, :sw] = line[:, 256 * k:256 * k + sw]
                r[:8] = [x0 + 256 * k, y0, sw, lh, 0, ty, sw, lh]
                ty += lh
            else:
                r[:8] = [x0, y0, 8, 8, 248, 248, 8, 8]          # empty corner: draws nothing
    table = bytearray(table_old)
    for i, r in enumerate(recs):
        struct.pack_into("<9h", table, 8 + 28 * i + 6, *r)
    return write(sheet), bytes(table)


SAFE = (32, 608)        # episode cards: the game shows only x 0-639 of the 768-wide picture; TV-safe margin


def make_episode(packed, first, second):
    head, nx, ny, tiles = wl_split(packed)
    pic = wl_join(nx, ny, tiles)
    lines = ink_lines(pic)
    assert len(lines) == 2, lines
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = lines
    blank = np.zeros_like(pic)
    f, d = lettering(pic.shape[1], pic.shape[0],
                     [(first, max(ax0, SAFE[0]), ay0, SAFE[1], ay1, "left"),
                      (second, SAFE[0], by0, SAFE[1], by1, "centre")], outline=2, scale=0.95)
    return wl_write(head, nx, tiles, over(blank, f, d))


def ink_out(rgba, box, thresh=60):
    """Remove thin lettering on a busy background: a pixel is ink when it is far from the median of its
    15x15 neighbourhood; ink (grown by 1 px) is refilled by repeated averaging of the pixels around it."""
    x0, y0, x1, y1 = box
    a = rgba[y0:y1, x0:x1].astype(np.float32)
    med = np.stack([np.asarray(Image.fromarray(rgba[y0:y1, x0:x1, c]).filter(ImageFilter.MedianFilter(15)),
                               np.float32) for c in range(3)], -1)
    ink = np.abs(a[:, :, :3] - med).sum(-1) > thresh
    ink = np.asarray(Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    known = ~ink
    out = a.copy()
    out[ink] = 0
    for _ in range(200):
        if known.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(known.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            k = np.roll(known, (dy, dx), (0, 1))
            acc += np.roll(out, (dy, dx), (0, 1)) * k[:, :, None]
            cnt += k
        new = ~known & (cnt > 0)
        out[new] = acc[new] / cnt[new][:, None]
        known = known | new
    res = rgba.copy()
    res[y0:y1, x0:x1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    return res


def make_wl_lines(packed, boxes):
    """boxes: [x0, y0, x1, y1, text(, options)]: the box is painted out and the text drawn in it. Options:
    "to": [x0, y0, x1, y1] box for the English (default the same), "align" left/right/centre, "font" "bold"
    (sans, as the game's control guides), "colour" [r, g, b], "scale" (letter size / box height), "size" (fixed
    letter size in pixels), "fill" "rows" (refill each row by blending its two ends: horizontal bands), "edge" [r, g, b] outline colour,
    "plain" (no outline or shadow: black letters in speech bubbles), "fill" "ink" (remove only the letters'
    pixels: thin handwriting on a busy background; "ink" = threshold), "fill" "bubble" (non-white -> white:
    the box must lie inside a white speech bubble)."""
    head, nx, ny, tiles = wl_split(packed)
    pic = wl_join(nx, ny, tiles)
    groups = {}
    for box in boxes:
        x0, y0, x1, y1, text = box[:5]
        opt = box[5] if len(box) > 5 else {}
        if x1 <= x0 or y1 <= y0:
            pass                                # text only
        elif opt.get("fill") == "bubble":         # black letters on a white speech bubble: all non-white -> white
            part = pic[y0:y1, x0:x1]
            lum = part[:, :, :3].astype(int).sum(-1)
            white = part[lum == lum.max()][0].copy()
            part[lum < lum.max() - 6] = white
        elif opt.get("fill") == "ink":            # only the letters: pixels far from the box's usual colours,
            pic = ink_out(pic, (x0, y0, x1, y1), opt.get("ink", 60))   # refilled from their neighbours
        elif opt.get("fill") == "rows":           # horizontal bands: each row blends its two ends
            a, b = pic[y0:y1, x0 - 2].astype(np.float32), pic[y0:y1, x1 + 1].astype(np.float32)
            w = np.linspace(0, 1, x1 - x0)[None, :, None]
            pic[y0:y1, x0:x1] = (a[:, None, :] * (1 - w) + b[:, None, :] * w + 0.5).astype(np.uint8)
        else:
            pic = paint_out(pic, (x0, y0, x1, y1))
        if not text:
            continue                            # paint only
        tx0, ty0, tx1, ty1 = opt.get("to", (x0, y0, x1, y1))
        key = (opt.get("font", "serif"), tuple(opt.get("colour", (255, 255, 255))), opt.get("scale", 0.8),
               opt.get("size"), tuple(opt.get("edge", (10, 10, 20))), bool(opt.get("plain")))
        groups.setdefault(key, []).append((text, tx0, ty0, tx1, ty1, opt.get("align", "centre")))
    for (font, colour, scale, size, edge, plain), items in groups.items():
        f, d = lettering(pic.shape[1], pic.shape[0], items, font=BOLD if font == "bold" else SERIF,
                         outline=0 if plain else (2 if font == "serif" else 1), shadow=font == "serif" and not plain,
                         scale=scale, size=size)
        if colour == (255, 255, 255) and edge == (10, 10, 20):
            pic = over(pic, f, d)
        else:
            pic = colour_over(pic, f, d, colour, edge)
    return wl_write(head, nx, tiles, pic)


def make_title(packed, credit):
    head, nx, ny, tiles = wl_split(packed)
    pic = wl_join(nx, ny, tiles)
    # copyright lines: rows 394-430, x 30-277, plain white sans ~13 px: the credit goes on the right, same rows;
    # only x 0-640 of the 768-wide picture is on screen: end at 600 (TV-safe)
    f, d = lettering(pic.shape[1], pic.shape[0], [(credit, 300, 413, 600, 430, "right")],
                     font=SANS, outline=0, shadow=False)
    return wl_write(head, nx, tiles, over(pic, f, d, colour=235))


def gradient_over(rgba, fill, dark, stops):
    """Lettering with a vertical colour gradient per line box: stops = [(fraction, (r, g, b)), ...] over the
    rows where fill is set (each row block separately)."""
    h = rgba.shape[0]
    col = np.zeros((h, 3), np.float32)
    rows = np.nonzero(fill.max(1) > 0.05)[0]
    if len(rows):
        y0, y1 = rows.min(), rows.max() + 1
        for y in range(h):
            t = min(1, max(0, (y - y0) / max(1, y1 - y0 - 1)))
            for (fa, ca), (fb, cb) in zip(stops, stops[1:]):
                if fa <= t <= fb:
                    k = (t - fa) / max(1e-6, fb - fa)
                    col[y] = np.array(ca) * (1 - k) + np.array(cb) * k
                    break
    base = rgba.astype(np.float32) / 255
    a_t = np.maximum(fill, dark)
    a_b = base[:, :, 3]
    a_o = a_t + a_b * (1 - a_t)
    out = np.zeros_like(base)
    for c in range(3):
        g = np.where(a_t > 0, fill / np.maximum(a_t, 1e-6), 0) * col[:, c][:, None] / 255
        out[:, :, c] = np.where(a_o > 0, (g * a_t + base[:, :, c] * a_b * (1 - a_t)) / np.maximum(a_o, 1e-6), 0)
    out[:, :, 3] = a_o
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


STRIP_STOPS = [(0, (40, 225, 185)), (0.35, (150, 245, 235)), (0.5, (255, 255, 255)), (1, (205, 175, 235))]


_CORNERS = {}


def lv_corners():
    """Clean "Lv.N" corners (rows 0-31, x 222-255 of a band) for N = 1..8: from bands with no name (strip
    GRP 182 has one name), and for N = 1 (always under a name) the value most strips agree on, pixel by pixel."""
    if not _CORNERS:
        r = read(open(os.path.join(GRP_DIR, "0182.bin"), "rb").read())
        for k in range(1, 8):
            _CORNERS[k + 1] = r[k * 32:(k + 1) * 32, 222:].copy()
        stack = []
        for key in table().get("strips", {}):
            r = read(open(os.path.join(GRP_DIR, "%s.bin" % key), "rb").read())
            stack.append(r[0:32, 222:].reshape(-1, 4))
        stack = np.stack(stack)                       # strips x pixels x 4
        out = np.zeros(stack.shape[1:], np.uint8)
        for i in range(stack.shape[1]):
            vals, counts = np.unique(stack[:, i], axis=0, return_counts=True)
            out[i] = vals[counts.argmax()]
        _CORNERS[1] = out.reshape(32, 34, 4)
        # the name never reaches the corner's top rows in the clean bands: blank them in all
        _CORNERS[1][:, :17] = _CORNERS[2][:, :17]     # "Lv." is the same in every corner
        for k in _CORNERS:
            _CORNERS[k][:17] = 0                      # digits start at row 17: above is name, never corner
    return _CORNERS


def make_strip(old, names):
    """Attack-name strip: 8 bands of 32 rows; band k = name k (right-aligned), level arrows and "Lv.k+1".
    The last band has arrows only: it gives the arrows for every band (cut at that band's own first arrow);
    the band's own "Lv" corner (digit x >= 238 rows >= 15, "Lv." x 226-237 rows >= 20) is kept."""
    pic = read(old)
    out = np.zeros_like(pic)
    arrows = pic[7 * 32:8 * 32]
    for k in range(8):
        band = pic[k * 32:(k + 1) * 32]
        if k >= len(names) or not names[k]:
            out[k * 32:(k + 1) * 32] = band
            continue
        ink = band[26:32, :, 3] > 100
        xs = np.nonzero(ink.any(0))[0]
        x_i = int(xs.min()) if len(xs) else 256
        new = np.zeros_like(band)
        new[:, x_i - 2:] = arrows[:, x_i - 2:]
        new[:, 222:] = lv_corners()[k + 1]          # (the arrows band's own "Lv.8" removed)
        f, d = lettering(256, 32, [(names[k], 4, 2, 236, 22, "right")], font="C:/Windows/Fonts/arialbi.ttf",
                         outline=1, shadow=False, scale=1.25)
        sh = np.zeros_like(d)
        sh[2:, 2:] = d[:-2, :-2]
        d = np.maximum(d, sh)
        out[k * 32:(k + 1) * 32] = gradient_over(new, f, d, STRIP_STOPS)
    return write(out)


BOLD = "C:/Windows/Fonts/arialbd.ttf"


def colour_over(rgba, fill, dark, fg, edge):
    """Lettering in colour fg with a dark edge colour (both RGB)."""
    base = rgba.astype(np.float32)
    a_t = np.maximum(fill, dark)
    letter = np.where(fill[:, :, None] >= dark[:, :, None] * 0.999, np.array(fg, np.float32),
                      np.array(fg, np.float32) * (fill / np.maximum(a_t, 1e-6))[:, :, None]
                      + np.array(edge, np.float32) * (1 - fill / np.maximum(a_t, 1e-6))[:, :, None])
    out = base.copy()
    a_b = base[:, :, 3] / 255
    a_o = a_t + a_b * (1 - a_t)
    for c in range(3):
        out[:, :, c] = np.where(a_o > 0, (letter[:, :, c] * a_t + base[:, :, c] * a_b * (1 - a_t)) / np.maximum(a_o, 1e-6), 0)
    out[:, :, 3] = a_o * 255
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def make_sheet(old, edits):
    """Sprite sheets (SHTX with a sprite table): each edit [x0, y0, x1, y1, text, style]:
      plate  HUD gauge label: box refilled from the 2 clean columns just right of it, pale letters
      pause  box refilled with its corner colour, green letters
      grade  box cleared, big white serif letter with a grey edge (rank marks)
      banner box cleared, white serif letters with a dark edge and shadow (race calls, GRP 30)
      rings  box refilled with its corner colour, thin yellow letters with cyan / black rings
             (hit counter "HITS" look, GRP 9)
      blank  (palette indices) every pixel in the box that is not the box's most common index becomes it:
             removes a kanji from a flat panel (GRP 3 空 "empty" move slot -> plain slot)"""
    pic = read(old).copy()
    for x0, y0, x1, y1, text, style in edits:
        if style in ("plate", "blank"):
            continue                                  # done on palette indices below (two colour sets)
        elif style == "pause":
            pic[y0:y1, x0:x1] = pic[y0 + 1, x0 + 1]
            f, d = lettering(256, 256, [(text, x0 + 4, y0 + 4, x1 - 4, y1 - 4, "centre")], font=BOLD, outline=1,
                             shadow=False, scale=1.0)
            pic = colour_over(pic, f, d, (0, 160, 40), (0, 70, 20))
        elif style == "grade":
            pic[y0:y1, x0:x1] = 0
            f, d = lettering(256, 256, [(text, x0 + 4, y0 + 2, x1 - 4, y1 - 2, "centre")], font=SERIF, outline=2,
                             shadow=False, scale=1.3)
            pic = colour_over(pic, f, d, (255, 255, 255), (90, 90, 90))
        elif style == "rings":
            pic[y0:y1, x0:x1] = pic[y0 + 1, x0 + 1]
            im = Image.new("L", (x1 - x0, y1 - y0), 0)
            f = ImageFont.truetype(BOLD, 20)
            b = f.getbbox(text)
            ImageDraw.Draw(im).text(((x1 - x0 - b[2] - b[0]) // 2, (y1 - y0 - b[3] - b[1]) // 2), text, font=f,
                                    fill=255)
            m = np.asarray(im) > 110
            prev = m
            layers = [(m, (255, 255, 0))]
            for colour in ((0, 255, 255), (0, 0, 0)):
                grown = np.asarray(Image.fromarray(prev.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
                layers.append((grown & ~prev, colour))
                prev = grown
            box = pic[y0:y1, x0:x1]
            for mask, colour in layers:
                box[mask] = colour + (255,)
        elif style == "banner":
            pic[y0:y1, x0:x1] = 0
            f, d = lettering(256, 256, [(text, x0 + 2, y0 + 3, x1 - 2, y1 - 3, "centre")], font=SERIF, outline=2,
                             shadow=True, scale=1.2)
            pic = colour_over(pic, f, d, (255, 255, 255), (20, 20, 20))
    plates = [e for e in edits if e[5] == "plate"]
    blanks = [e for e in edits if e[5] == "blank"]
    if not plates and not blanks:
        return write(pic)
    # HUD plates are drawn with two colour sets (blue and orange) on the same pixels: work on palette indices
    # only. Background refilled with the indices of the 2 clean columns just right of the box; letters in
    # the index the Japanese letters used most (the "body" colour in both sets).
    px = np.frombuffer(old[1028:], np.uint8).reshape(256, 256).copy()
    for x0, y0, x1, y1, text, style in plates:
        box = px[y0:y1, x0:x1].ravel()
        cols = px[y0:y1, x1:x1 + 2].ravel()
        pal = _swap(np.frombuffer(old[4:1028], np.uint8).reshape(256, 4)).astype(int)
        bright = (pal[:, :3].sum(1) >= 500) & (pal[:, 3] == 255)
        counts = np.bincount(box, minlength=256) * bright
        body = int(counts.argmax())
        for x in range(x0, x1):
            px[y0:y1, x] = px[y0:y1, x1 + (x - x1) % 2]
        f, d = lettering(256, 256, [(text, x0, y0 + 3, x1, y1 - 3, "centre")], font=BOLD, outline=0,
                         shadow=False, scale=1.15)
        px[(f > 0.45)] = body
    for x0, y0, x1, y1, _text, _style in blanks:
        box = px[y0:y1, x0:x1]
        box[:] = int(np.bincount(box.ravel(), minlength=256).argmax())
    return old[:1028] + px.tobytes()


def changed():
    t = table()
    out = {}
    for key, text in t.get("cards", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_card(old, text))
    for key, text in t.get("cards_sans", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_card(old, text, font=BOLD))
    for key, spec in t.get("tile_rows", {}).items():
        n, tn = int(key), int(spec["table"])
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        told = open(os.path.join(GRP_DIR, "%04d.bin" % tn), "rb").read()
        new, tnew = make_tile_rows(old, told, spec)
        out[n], out[tn] = (old, new), (told, tnew)
    for key, spec in t.get("tiles", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_tiles(old, spec))
    for key, text in t.get("brush", {}).items():
        out.update(make_brush(int(key), text))
    for key, text in t.get("warnings", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_warning(old, text))
    for key, names in t.get("strips", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_strip(old, names))
    for key, edits in t.get("sheets", {}).items():
        n = int(key)
        old = open(os.path.join(GRP_DIR, "%04d.bin" % n), "rb").read()
        out[n] = (old, make_sheet(old, edits))
    for key, (a, b) in t.get("episodes", {}).items():
        n = int(key)
        old = grp_packed(n)
        out[n] = (old, make_episode(old, a, b))
    for key, boxes in t.get("wl_lines", {}).items():
        n = int(key)
        old = grp_packed(n)
        out[n] = (old, make_wl_lines(old, boxes))
    if t.get("title_credit"):
        old = grp_packed(TITLE)
        out[TITLE] = (old, make_title(old, t["title_credit"]))
    return out


def picture(data):
    if data[:4] == b"WL01":
        _, nx, ny, tiles = wl_split(data)
        return wl_join(nx, ny, tiles)
    if data[:4] == b"SHTX":
        return read(data)
    raise ValueError("not a picture")


def flat(rgba, bg=(60, 60, 90)):
    al = rgba[:, :, 3:4].astype(np.float32) / 255
    return (rgba[:, :, :3] * al + np.array(bg) * (1 - al)).astype(np.uint8)


def preview(only=None):
    out = os.path.join(ROOT, "work", "pics", "en_preview")
    os.makedirs(out, exist_ok=True)
    for n, (old, new) in sorted(changed().items()):
        if only and n not in only:
            continue
        a, b = flat(picture(old)), flat(picture(new))
        if n in CARDS or str("%04d" % n) in table().get("cards_sans", {}):
            a, b = flat(card_join(picture(old))), flat(card_join(picture(new)))
        Image.fromarray(np.concatenate([a, b], 0)).save(os.path.join(out, "%04d.png" % n))
        print(n, len(old), "->", len(new) if isinstance(new, archive.Packed) else len(lz.compress(new)))
    print(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["preview"]:
        preview({int(a) for a in sys.argv[2:]} or None)
