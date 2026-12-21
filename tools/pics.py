"""Pictures with Japanese lettering -> English (script/pictures.json).

pictures.json: {"SHEET": {"boxes": [[x0, y0, x1, y1, "English", style?], ...]}, ...}
  Each box is painted out with the sheet's background colour (most common colour, usually transparent or the
  menus' translucent grey) and the English is lettered in it, centred, in Bahnschrift (the widest of Bold /
  Bold SemiCondensed / Bold Condensed that fits, then smaller). Styles (colours sampled from the game's own):
    label  pale pink fill, dark teal edge, soft black shadow (menu words)
    title  big pink titles: white-pink fill, magenta edge, dark shadow
    plain  white with a dark edge
  New pixels are matched to the sheet's existing palette, so everything else stays byte-identical.

  python -X utf8 tools/pics.py preview      -> work/pics/*.png (before | after, 2x)
build.py calls changed() -> {name: new unpacked SGTX bytes}.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sgtx  # noqa: E402

GRP_DIR = os.path.join(ROOT, "work", "unpacked", "GRP")
TABLE = os.path.join(ROOT, "script", "pictures.json")
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
WIDTHS = [b"Bold", b"Bold SemiCondensed", b"Bold Condensed"]
STYLES = {
    "label": dict(fill=(254, 228, 228, 255), edge=(14, 55, 68, 255), shadow=(0, 0, 0, 200)),
    "title": dict(fill=(255, 236, 246, 255), edge=(190, 40, 150, 255), shadow=(40, 0, 30, 220)),
    "plain": dict(fill=(255, 255, 255, 255), edge=(20, 20, 30, 255), shadow=(0, 0, 0, 160)),
    "copyright": dict(fill=(114, 70, 82, 255), edge=(255, 255, 255, 110), shadow=(0, 0, 0, 0), edgew=2,
                      font="C:/Windows/Fonts/segoeui.ttf"),
    "banner": dict(fill=(255, 255, 255, 255), edge=(0, 0, 0, 170), shadow=(0, 0, 0, 0), edgew=3,
                   font="C:/Windows/Fonts/segoeui.ttf"),
    "banner2": dict(fill=(255, 255, 255, 255), edge=(0, 0, 0, 190), shadow=(0, 0, 0, 0), edgew=3,
                    font="C:/Windows/Fonts/seguisb.ttf"),
    "stone": dict(fill=(205, 205, 210, 255), edge=(40, 40, 48, 255), shadow=(0, 0, 0, 220), edgew=2),
    "legend": dict(fill=(128, 0, 128, 137), edge=(0, 0, 0, 85), shadow=(0, 0, 0, 247)),
    "header": dict(fill=(236, 226, 252, 255), edge=(84, 40, 104, 255), shadow=(30, 10, 40, 200)),
}
S = 4   # drawn 4x larger, then reduced (smooth edges)


def font(var, size):
    if isinstance(var, str):                     # a font file without width variations
        return ImageFont.truetype(var, size)
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_name(var)
    return f


_D = ImageDraw.Draw(Image.new("L", (1, 1)))


def bbox(f, text):
    if "\n" in text:
        return _D.multiline_textbbox((0, 0), text, font=f, align="center", spacing=0)
    return f.getbbox(text)


def fit_font(text, w, h, top=None, widths=None):
    """Largest size (<= box height, <= top) and widest variation whose text fits w x h (in 4x pixels)."""
    for size in range(min(int(h * 1.05), top or 10 ** 6), 5, -1):
        for var in widths or WIDTHS:
            f = font(var, size)
            x0, y0, x1, y1 = bbox(f, text)
            if x1 - x0 <= w and y1 - y0 <= h:
                return f
    return font(WIDTHS[-1], 6)


def lettering(w, h, text, style, align="c", vpad=2, dy=0, size=None):
    st = STYLES[style]
    W, H = w * S, h * S
    pad = 2 * S
    widths = [st["font"]] if "font" in st else None
    f = fit_font(text, W - 2 * pad, H - 2 * vpad * S, size and size * S, widths)
    x0, y0, x1, y1 = bbox(f, text)
    ox = {"c": (W - (x1 - x0)) // 2 - x0, "l": pad - x0, "r": W - pad - x1}[align]
    oy = (H - (y1 - y0)) // 2 - y0 + dy * S
    mask = Image.new("L", (W, H), 0)
    if "\n" in text:
        ImageDraw.Draw(mask).multiline_text((ox, oy), text, font=f, fill=255, align="center", spacing=0)
    else:
        ImageDraw.Draw(mask).text((ox, oy), text, font=f, fill=255)
    k = 2 * S * st.get("edgew", 1) + 1
    edge = mask.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(S * (st.get("edgew", 1) - 1) / 2 or 0.01))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), st["shadow"])
    sh.putalpha(edge.point(lambda v: v * st["shadow"][3] // 255))
    out.alpha_composite(sh, (S, S))
    e = Image.new("RGBA", (W, H), st["edge"])
    e.putalpha(edge.point(lambda v: v * st["edge"][3] // 255))
    out.alpha_composite(e)
    fi = Image.new("RGBA", (W, H), st["fill"])
    fi.putalpha(mask)
    out.alpha_composite(fi)
    return out.resize((w, h), Image.LANCZOS)


def table():
    return json.load(open(TABLE, encoding="utf-8")) if os.path.exists(TABLE) else {}


def make(name, spec):
    """-> (old RGBA image, new RGBA image, new SGTX bytes)."""
    raw = open(os.path.join(GRP_DIR, name), "rb").read()
    b, w, h, bpp = sgtx.info(raw)
    pal = sgtx.palette(b, bpp)
    off = 8 + (1024 if bpp == 8 else 64)
    if bpp == 8:
        idx = np.frombuffer(b[off:off + w * h], np.uint8).reshape(h, w).copy()
    else:
        p = np.frombuffer(b[off:off + w * h // 2], np.uint8)
        idx = np.stack([p & 15, p >> 4], 1).reshape(h, w).copy()
    palarr = np.array(pal, int)
    vals, cnt = np.unique(idx, return_counts=True)
    bg = int(vals[cnt.argmax()])
    old = sgtx.decode(raw)
    for box in spec["boxes"]:
        x0, y0, x1, y1, text = box[:5]
        style = box[5] if len(box) > 5 and box[5] else spec.get("style", "label")
        align = box[6] if len(box) > 6 else "c"
        if spec.get("inpaint"):
            # lettering on a picture: dark ink (and its soft edge) filled in from the surroundings
            reg = palarr[idx[y0:y1, x0:x1]][:, :, :3].astype(float)
            ink = reg.sum(2) < spec.get("ink", 380)
            m = ink.copy()
            for _ in range(spec.get("grow", 1)):      # the old lettering's halo too
                g = m.copy()
                g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
                m = g
            if m.any():
                img = reg.copy()
                known = ~m
                for _ in range(200):
                    acc = np.zeros_like(img); n = np.zeros(m.shape)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        sh_img = np.roll(img, (dy, dx), (0, 1)); sh_k = np.roll(known, (dy, dx), (0, 1))
                        acc += sh_img * sh_k[:, :, None]; n += sh_k
                    upd = m & (n > 0)
                    img[upd] = acc[upd] / n[upd][:, None]
                    known = known | upd
                rgba = np.dstack([img, np.full(m.shape, 255.0)])
                d = ((rgba[:, :, None, :] - palarr[None, None, :, :]) ** 2).sum(3)
                newidx = d.argmin(2)
                idx[y0:y1, x0:x1][m] = newidx[m]
        elif "texture" in spec:
            # textured background: pixels unlike the texture (the old lettering) take the texture's pixel
            tx0, ty0, tx1, ty1 = spec["texture"]
            tex = idx[ty0:ty1, tx0:tx1]
            texcols = np.vstack([palarr[np.unique(tex)][:, :3], palarr[[bg]][:, :3]])
            reg = idx[y0:y1, x0:x1]
            rgb = palarr[reg][:, :, :3]
            dist = np.sqrt(((rgb[:, :, None, :] - texcols[None, None]) ** 2).sum(3)).min(2)
            dist_tex = np.sqrt(((rgb[:, :, None, :] - texcols[None, None, :-1]) ** 2).sum(3)).min(2)
            strip_rows = (reg != bg).mean(1) > 0.6          # rows of the textured strip: no background allowed
            dist[strip_rows] = dist_tex[strip_rows]
            ys, xs = np.nonzero(dist > spec.get("thresh", 40))
            th, tw = tex.shape
            reg[ys, xs] = tex[(ys + y0) % th, (xs + x0) % tw]
            if len(box) > 7:
                # strip rows rebuilt from the same row's clean columns (keeps the strip's lines and grain)
                cx0, cx1 = box[7]
                rng = np.random.default_rng(x0 * 1000 + y0)
                for yy in np.nonzero(strip_rows)[0]:
                    src = idx[y0 + yy, cx0:cx1]
                    reg[yy, :cx0 - x0] = src[rng.integers(0, len(src), cx0 - x0)]
        else:
            local = spec.get("local")       # use the box's own background entry and colours (like the original)
            if local:
                v, c = np.unique(idx[y0:y1, x0:x1], return_counts=True)
                allowed = v
                idx[y0:y1, x0:x1] = v[c.argmax()]
            else:
                idx[y0:y1, x0:x1] = bg
        if not text:
            continue
        base = Image.fromarray(palarr[idx[y0:y1, x0:x1]].astype(np.uint8), "RGBA")
        base.alpha_composite(lettering(x1 - x0, y1 - y0, text, style, align,
                                      spec.get("vpad", 2), spec.get("dy", 0), spec.get("size")))
        a = np.array(base).astype(int)
        cand = np.array(spec["only"]) if "only" in spec else allowed if spec.get("local") else np.arange(len(palarr))
        d = ((a[:, :, None, :] - palarr[cand][None, None, :, :]) ** 2 * np.array([1, 1, 1, 2])).sum(3)
        idx[y0:y1, x0:x1] = cand[d.argmin(2)]
    # store: same header and palette, new pixels
    if bpp == 8:
        px = idx.astype(np.uint8).tobytes()
    else:
        f = idx.reshape(-1).astype(np.uint8)
        px = (f[0::2] | (f[1::2] << 4)).tobytes()
    new = b[:off] + px
    return old, sgtx.decode(new), new


def changed():
    return {n: make(n, s)[2] for n, s in table().items() if not n.startswith("_")}


def preview():
    out = os.path.join(ROOT, "work", "pics")
    os.makedirs(out, exist_ok=True)
    for n, s in table().items():
        if n.startswith("_"):
            continue
        old, new, _ = make(n, s)
        w, h = old.size
        sheet = Image.new("RGBA", (w * 4 + 8, h * 2), (40, 40, 60, 255))
        for i, im in enumerate((old, new)):
            bgim = Image.new("RGBA", im.size, (40, 40, 60, 255))
            bgim.alpha_composite(im)
            sheet.paste(bgim.resize((w * 2, h * 2), Image.NEAREST), (i * (w * 2 + 8), 0))
        sheet.convert("RGB").save(os.path.join(out, n + ".png"))
        print(n, "->", os.path.join(out, n + ".png"))


if __name__ == "__main__":
    if sys.argv[1:] == ["preview"]:
        preview()
