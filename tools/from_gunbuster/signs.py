r"""English on the signs painted into the 3D world (textures of the MAP / CHR / OBJ / PRV archives, SHTX
256x256, NOTES.md "Pictures"). The user chose to translate all of them (DECISIONS.md 27).

script/signs.json: {"MAP/0290": [[x0, y0, x1, y1, "text", {options}], ...], ...}
  The box is wiped (filled with the sign's plate colour) and the text drawn in it, fitted to the box
  ("\n" = new line). A texture with exactly the same bytes in another file gets the same edits.
  Options:
    fill    "flat" (default: the most common colour on the box's border), "paint" (blend in from the
            surroundings: textured plates), "rows" / "cols" (blend each row / column between its two ends),
            "ink" (remove only the letter pixels), "key" (pixels within "key" of the
            letter colour become "to" [r, g, b, a]), "none", or [r, g, b(, a)]
    colour  letter colour [r, g, b] (default: the box's ink, the colour most unlike the plate)
    edge    outline colour [r, g, b] (default none), shadow (bool)
    font    "sans" (default, Arial Bold), "serif" (Cambria Bold), "hand" (Segoe Print Bold), "narrow"
    rot     90 (text reads bottom to top) / -90 (top to bottom, for signs written downwards)
    keep    [[x0, y0, x1, y1], ...] original pixels put back after drawing (seams between panels)
    behind  brightness limit: letters only over darker pixels of the original (text behind a figure)
    mirror  true: letters drawn mirrored (the game shows this texture flipped)
    thick   0-1: strokes grown by one pixel at that strength
    poly    [[x, y], ...] outline: nothing outside it changes (slanted plates)
    angle   degrees (counter-clockwise): text drawn in "text_wh" [w, h], turned, centred on the box
            centre (or "centre": [x, y])
    align   left / right / centre (default), size (fixed letter size in px), pad (px kept free, default 1)
Changed pixels take the nearest colour of the texture's own palette (other pixels stay exactly as they were),
unless "requant": true is given in the texture's first item.

python tools/signs.py view MAP/0290 [x0 y0 x1 y1]   zoomed picture with a 16 px grid -> work/pics/signs/
python tools/signs.py preview [MAP/0290 ...]          before / after -> work/pics/signs/
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pics  # noqa: E402

ROOT = os.path.dirname(HERE)
UNP = os.path.join(ROOT, "work", "unpacked")
TABLE = os.path.join(ROOT, "script", "signs.json")
OUT = os.path.join(ROOT, "work", "pics", "signs")
FONTS = {"sans": "C:/Windows/Fonts/arialbd.ttf", "serif": pics.SERIF, "hand": "C:/Windows/Fonts/segoeprb.ttf",
         "narrow": "C:/Windows/Fonts/bahnschrift.ttf", "plain": "C:/Windows/Fonts/arial.ttf"}
ARCS = ("MAP", "CHR", "OBJ", "PRV")


def path(key):
    arc, n = key.split("/")
    return os.path.join(UNP, arc, "%04d.bin" % int(n))


def load(key):
    """RGBA picture of a texture (SHTX) or of a GRP full-screen picture (WL01, key "GRP/0625")."""
    if key.startswith("GRP/"):
        head, nx, ny, tiles = pics.wl_split(pics.grp_packed(int(key[4:])))
        return pics.wl_join(nx, ny, tiles)
    return pics.read(open(path(key), "rb").read())


def raw(key):
    return pics.grp_packed(int(key[4:])) if key.startswith("GRP/") else open(path(key), "rb").read()


def border_colour(pic, x0, y0, x1, y1):
    ring = np.concatenate([pic[y0, x0:x1], pic[y1 - 1, x0:x1], pic[y0:y1, x0], pic[y0:y1, x1 - 1]])
    vals, counts = np.unique(ring.reshape(-1, 4), axis=0, return_counts=True)
    return vals[counts.argmax()]


def _pm(c):
    """Premultiplied RGBA (so fully transparent pixels all look alike)."""
    c = c.astype(np.int32)
    return np.concatenate([c[..., :3] * c[..., 3:4] // 255, c[..., 3:4]], -1)


def ink_colour(part, plate):
    d = np.abs(_pm(part) - _pm(plate)).sum(-1)
    if d.max() < 40:
        return np.array([0, 0, 0, 255], np.uint8)
    far = part[d >= max(40, d.max() * 0.4)].reshape(-1, 4)
    q = _pm(far) // 48
    vals, inv, counts = np.unique(q, axis=0, return_inverse=True, return_counts=True)
    sel = far[inv.ravel() == counts.argmax()]
    return sel[sel[:, 3].argmax()] if plate[3] < 128 else np.median(sel, 0).astype(np.uint8)


def text_mask(w, h, text, font, size=None, align="centre", pad=1, fit_only=False):
    """Coverage 0-1 (h x w) of text fitted inside w x h (lines split on \n); fit_only: the fitted size."""
    big = 4
    lines = text.split("\n")
    W, H = (w - 2 * pad) * big, (h - 2 * pad) * big
    s = size * big if size else H // len(lines) + 8
    while True:
        f = ImageFont.truetype(FONTS[font], max(4, s))
        boxes = [f.getbbox(t or " ") for t in lines]
        asc, desc = f.getmetrics()
        lh = int((asc + desc) * 0.92)
        tw = max(b[2] - b[0] for b in boxes)
        top = min(b[1] for b in boxes[:1])
        th = lh * (len(lines) - 1) + (boxes[-1][3]) - top
        if size or (tw <= W and th <= H) or s <= 8:
            break
        s -= 2
    if fit_only:
        return s // big
    im = Image.new("L", (w * big, h * big))
    d = ImageDraw.Draw(im)
    y = pad * big + (H - th) // 2 - top
    for t, b in zip(lines, boxes):
        if align == "left":
            x = pad * big - b[0]
        elif align == "right":
            x = pad * big + W - (b[2] - b[0]) - b[0]
        else:
            x = pad * big + (W - (b[2] - b[0])) // 2 - b[0]
        d.text((x, y), t, font=f, fill=255)
        y += lh
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255


def blend(pic, x0, y0, x1, y1, mask, colour):
    part = pic[y0:y1, x0:x1].astype(np.float32)
    a = mask[:, :, None]
    c = np.array(colour[:3], np.float32)
    part[:, :, :3] = part[:, :, :3] * (1 - a) + c * a
    part[:, :, 3] = part[:, :, 3] * (1 - mask) + (colour[3] if len(colour) > 3 else 255) * mask
    pic[y0:y1, x0:x1] = np.clip(part + 0.5, 0, 255).astype(np.uint8)


def boxsize(it):
    x0, y0, x1, y1 = it[:4]
    o = it[5] if len(it) > 5 else {}
    return (x1 - x0, y1 - y0) if o.get("rot", 0) == 0 else (y1 - y0, x1 - x0)


def apply(pic, items):
    """Texture-level option (first item): "uniform": true = one letter size for all items (the smallest
    that fits each of them)."""
    orig = pic
    pic = pic.copy()
    uni = None
    if items and len(items[0]) > 5 and items[0][5].get("uniform"):
        uni = min(text_mask(*boxsize(it), it[4], (it[5] if len(it) > 5 else {}).get("font", "sans"),
                            pad=(it[5] if len(it) > 5 else {}).get("pad", 1), fit_only=True)
                  for it in items if it[4])
    for it in items:
        x0, y0, x1, y1, text = it[:5]
        o = it[5] if len(it) > 5 else {}
        before = pic.copy()
        part = pic[y0:y1, x0:x1]
        plate = border_colour(pic, x0, y0, x1, y1)
        ink = np.array(o["colour"], np.uint8) if "colour" in o else ink_colour(part, plate)
        fill = o.get("fill", "flat")
        if isinstance(fill, list):
            pic[y0:y1, x0:x1] = list(fill) + [255] * (4 - len(fill))
        elif fill == "flat":
            pic[y0:y1, x0:x1] = plate
        elif fill == "paint":
            pic = pics.paint_out(pic, (x0, y0, x1, y1), ring=4)
        elif fill == "key":                        # pixels near the letter colour -> "to" colour
            d = np.abs(part[:, :, :3].astype(int) - ink[:3].astype(int)).sum(-1)
            part[d < o.get("key", 90)] = o["to"]
        elif fill == "ink":
            pic = pics.ink_out(pic, (x0, y0, x1, y1), o.get("ink", 60))
        elif fill == "rows":
            a, b = pic[y0:y1, max(0, x0 - 1)].astype(np.float32), pic[y0:y1, min(255, x1)].astype(np.float32)
            w = np.linspace(0, 1, x1 - x0)[None, :, None]
            pic[y0:y1, x0:x1] = (a[:, None] * (1 - w) + b[:, None] * w + 0.5).astype(np.uint8)
        elif fill == "cols":
            a, b = pic[max(0, y0 - 1), x0:x1].astype(np.float32), pic[min(255, y1), x0:x1].astype(np.float32)
            w = np.linspace(0, 1, y1 - y0)[:, None, None]
            pic[y0:y1, x0:x1] = (a[None] * (1 - w) + b[None] * w + 0.5).astype(np.uint8)
        if "poly" in o:                            # changes only inside this outline (slanted plates)
            pm = Image.new("L", (pic.shape[1], pic.shape[0]))
            ImageDraw.Draw(pm).polygon([tuple(v) for v in o["poly"]], fill=255)
            inside = np.asarray(pm) > 0
            pic[~inside] = before[~inside]
        if not text:
            continue
        if "angle" in o:                           # slanted text: drawn in text_wh, turned, centred on the box
            tw, th = o["text_wh"]
            m = text_mask(tw, th, text, o.get("font", "sans"), o.get("size"), o.get("align", "centre"), o.get("pad", 1))
            mi = Image.fromarray((m * 255).astype(np.uint8)).rotate(o["angle"], Image.BICUBIC, expand=True)
            cx, cy = o.get("centre", ((x0 + x1) // 2, (y0 + y1) // 2))
            full = np.zeros(pic.shape[:2], np.float32)
            px, py = cx - mi.width // 2, cy - mi.height // 2
            full[py:py + mi.height, px:px + mi.width] = np.asarray(mi, np.float32) / 255
            if "edge" in o:
                e = np.asarray(Image.fromarray((full * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) / 255
                blend(pic, 0, 0, pic.shape[1], pic.shape[0], e, o["edge"])
            blend(pic, 0, 0, pic.shape[1], pic.shape[0], full, ink)
            continue
        rot = o.get("rot", 0)
        bw, bh = (x1 - x0, y1 - y0) if rot == 0 else (y1 - y0, x1 - x0)
        m = text_mask(bw, bh, text, o.get("font", "sans"), o.get("size", uni), o.get("align", "centre"), o.get("pad", 1))
        if rot == 90:
            m = np.rot90(m, 1)
        elif rot == -90:
            m = np.rot90(m, -1)
        if "behind" in o:                          # only where the picture is dark (text behind a figure)
            lum = orig[y0:y1, x0:x1, :3].astype(np.float32).mean(-1)
            m = m * (lum < o["behind"])
        if o.get("mirror"):                        # sign seen from behind (texture drawn mirrored)
            m = m[:, ::-1]
        m = np.ascontiguousarray(m)
        if o.get("thick"):                         # heavier strokes (marker-pen signs)
            m = np.maximum(m, np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)),
                                         np.float32) / 255 * o["thick"])
        if "edge" in o or o.get("shadow"):
            mi = Image.fromarray((m * 255).astype(np.uint8))
            e = np.asarray(mi.filter(ImageFilter.MaxFilter(3)), np.float32) / 255
            if o.get("shadow"):
                s = np.zeros_like(e); s[1:, 1:] = e[:-1, :-1]; e = np.maximum(e, s)
            blend(pic, x0, y0, x1, y1, e, o.get("edge", [0, 0, 0]))
        blend(pic, x0, y0, x1, y1, m, ink)
        for k0, l0, k1, l1 in o.get("keep", []):     # parts of the original put back (panel seams)
            pic[l0:l1, k0:k1] = orig[l0:l1, k0:k1]
    return pic


def table():
    return json.load(open(TABLE, encoding="utf8")) if os.path.exists(TABLE) else {}


def make(old, items):
    if old[:4] == b"WL01":
        head, nx, ny, tiles = pics.wl_split(old)
        return pics.wl_write(head, nx, tiles, apply(pics.wl_join(nx, ny, tiles), items))
    new = apply(pics.read(old), items)
    if items and len(items[0]) > 5 and items[0][5].get("requant"):
        return pics.write(new)
    return pics.write_keep(old, new)


def changed():
    """{archive: {file index: (old, new)}} for build.py; identical textures elsewhere get the same edits."""
    t = table()
    by_hash = {}
    for arc in ARCS:
        d = os.path.join(UNP, arc)
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.getsize(p) == 66564:
                by_hash.setdefault(hashlib.md5(open(p, "rb").read()).hexdigest(), []).append((arc, int(f[:4])))
    out = {}
    for key, items in t.items():
        if key.startswith("_"):
            continue
        old = raw(key)
        new = make(old, items)
        if key.startswith("GRP/"):
            out.setdefault("GRP", {})[int(key[4:])] = (old, new)
            continue
        for arc, n in by_hash[hashlib.md5(old).hexdigest()]:
            out.setdefault(arc, {})[n] = (old, new)
    return out


def view(key, box=None, zoom=None):
    os.makedirs(OUT, exist_ok=True)
    pic = pics.flat(load(key))
    x0, y0, x1, y1 = box or (0, 0, 256, 256)
    z = zoom or max(2, min(8, 1024 // max(x1 - x0, y1 - y0)))
    im = Image.fromarray(pic[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONTS["plain"], 11)
    step = 16 if (x1 - x0) > 64 else 4
    for x in range((x0 + step - 1) // step * step, x1, step):
        d.line([((x - x0) * z, 0), ((x - x0) * z, im.height)], fill=(255, 0, 255) if x % 64 == 0 else (255, 255, 0))
        d.text(((x - x0) * z + 2, 1), str(x), fill=(255, 0, 255), font=f)
    for y in range((y0 + step - 1) // step * step, y1, step):
        d.line([(0, (y - y0) * z), (im.width, (y - y0) * z)], fill=(255, 0, 255) if y % 64 == 0 else (255, 255, 0))
        d.text((1, (y - y0) * z + 1), str(y), fill=(255, 0, 255), font=f)
    p = os.path.join(OUT, "view_%s.png" % key.replace("/", "_"))
    im.save(p)
    print(p, im.size)


def preview(keys=None):
    os.makedirs(OUT, exist_ok=True)
    t = table()
    for key in keys or [k for k in t if not k.startswith("_")]:
        old = raw(key)
        a = pics.flat(pics.picture(old))
        b = pics.flat(pics.picture(make(old, t[key])))
        im = Image.new("RGB", (1024, 512))
        im.paste(Image.fromarray(a).resize((512, 512), Image.NEAREST), (0, 0))
        im.paste(Image.fromarray(b).resize((512, 512), Image.NEAREST), (512, 0))
        p = os.path.join(OUT, "pre_%s.png" % key.replace("/", "_"))
        im.save(p)
        print(p)


def crops(specs):
    """Before (top) / after (bottom) close-ups of several regions, stacked -> work/pics/signs/crops.png.
    specs: [(key, x0, y0, x1, y1), ...]"""
    t = table()
    rows = []
    for key, x0, y0, x1, y1 in specs:
        old = raw(key)
        z = max(1, min(6, 1000 // (2 * (x1 - x0))))
        for d in (old, make(old, t[key])):
            a = pics.flat(pics.picture(d))[y0:y1, x0:x1]
            rows.append(Image.fromarray(a).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST))
    W = max(r.width for r in rows)
    im = Image.new("RGB", (W, sum(r.height + 4 for r in rows)), (255, 0, 255))
    y = 0
    for r in rows:
        im.paste(r, (0, y)); y += r.height + 4
    p = os.path.join(OUT, "crops.png")
    im.save(p)
    print(p, im.size)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "crops":                      # crops KEY x0 y0 x1 y1 [KEY x0 y0 x1 y1 ...]
        crops([(a[i], *map(int, a[i + 1:i + 5])) for i in range(1, len(a), 5)])
    elif a and a[0] == "view":
        view(a[1], tuple(map(int, a[2:6])) if len(a) >= 6 else None)
    elif a and a[0] == "preview":
        preview(a[1:] or None)
    else:
        print(__doc__)
