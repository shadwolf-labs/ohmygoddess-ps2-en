r"""Ending staff roll (MOVIE/MOV0000.PSS): English labels on black boxes over the Japanese-only lines, moving
with the roll (tools/moviesubs.py "scroll" items).

The roll moves up 1.3389 TV lines a frame from frame 0 to its end (measured by matching frames 150 apart: 200.8
lines). `roll` stitches every 30th frame's right half (x 280-640) into one tall picture (row Y = screen y +
1.3389 * frame) and finds its text lines (pink letters) -> work/movie/roll.png, roll_N.png (numbered),
lines.json. `make` writes script/movies.json from script/credits_en.json ({"lines": {number: English}, "card"}).

  python -X utf8 tools/credits.py roll      (needs ffmpeg frames in work/movie/e30: see NOTES.md)
  python -X utf8 tools/credits.py make
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moviesubs  # noqa: E402
from game import ROOT  # noqa: E402

RATE = moviesubs.SCROLL_ROWS * 2      # TV lines a frame
X_CROP = 280
WORK = os.path.join(ROOT, "work", "movie")
SRC = os.path.join(ROOT, "script", "credits_en.json")
CAP = 15.5                            # TV lines from a letter cell's top to the middle of the capitals


def roll():
    import glob
    import numpy as np
    from PIL import Image, ImageDraw
    fs = sorted(glob.glob(os.path.join(WORK, "e30", "*.png")))
    h = int(448 + RATE * 30 * (len(fs) - 1)) + 2
    img = np.full((h, 640 - X_CROP, 3), 230, np.uint8)
    done = np.zeros(h, bool)
    for band in ((160, 201), (0, 448)):
        for k, f in enumerate(fs):
            a = np.asarray(Image.open(f).convert("RGB"))[:, X_CROP:]
            off = int(round(RATE * 30 * k))
            for y in range(*band):
                if y + off < h and not done[y + off]:
                    img[y + off] = a[y]
                    done[y + off] = True
    Image.fromarray(img).save(os.path.join(WORK, "roll.png"))
    r = img.astype(int)
    pink = r[:, :, 0] - r[:, :, 1] > 35
    rows = pink.any(1)
    spans, y = [], 0
    while y < h:
        if rows[y]:
            y0 = y
            while y < h and rows[y]:
                y += 1
            if spans and y0 - spans[-1][1] <= 3:
                spans[-1][1] = y
            else:
                spans.append([y0, y])
        else:
            y += 1
    out = []
    for y0, y1 in (s for s in spans if s[1] - s[0] >= 6):
        xs = np.nonzero(pink[y0:y1].any(0))[0]
        cl, s, p = [], xs[0], xs[0]
        for x in xs[1:]:
            if x - p > 14:
                cl.append([int(s) + X_CROP, int(p) + X_CROP])
                s = x
            p = x
        cl.append([int(s) + X_CROP, int(p) + X_CROP])
        out.append({"i": len(out), "y0": y0, "y1": y1, "x": cl})
    json.dump(out, open(os.path.join(WORK, "lines.json"), "w"))
    pic = Image.open(os.path.join(WORK, "roll.png")).convert("RGB")
    d = ImageDraw.Draw(pic)
    for ln in out:
        d.text((2, ln["y0"]), str(ln["i"]), fill=(0, 0, 255))
    for k in range(0, pic.height, 1100):
        pic.crop((0, k, pic.width, min(k + 1100, pic.height))).save(os.path.join(WORK, "roll_%d.png" % (k // 1100)))
    print(len(out), "lines")


def label(x0, x1, y0, y1, text, table):
    """Box + left-aligned text over Japanese ink x0..x1, y0..y1 (TV lines) -> (parts in TV lines, box top)."""
    w = moviesubs.width(moviesubs.clean(text), table)
    bx0, bx1 = x0 - 6, max(x1, x0 + w) + 6
    by0, by1 = y0 - 4, y1 + 4
    ty = (y0 + y1) / 2 - CAP
    return bx0, bx1, by0, by1, ty


def make():
    spec = json.load(open(SRC, encoding="utf-8"))
    lines = {str(ln["i"]): ln for ln in json.load(open(os.path.join(WORK, "lines.json")))}
    _, table = moviesubs.build_font()
    items = []
    for k, text in sorted(spec["lines"].items(), key=lambda kv: int(kv[0])):
        ln = lines[k]
        bx0, bx1, by0, by1, ty = label(ln["x"][0][0], ln["x"][-1][1], ln["y0"], ln["y1"], text, table)
        f0 = max(0, math.ceil((by0 - 448) / RATE))
        f1 = math.ceil(by1 / RATE) + 1
        sh = RATE * f0
        parts = [["box", bx0, int(math.floor((by0 - sh) / 2)), bx1, int(math.ceil((by1 - sh) / 2))],
                 ["text", ln["x"][0][0], int(round((ty - sh) / 2)), moviesubs.clean(text)]]
        if bx1 > 634:
            raise SystemExit("credits: line %s too wide (%d)" % (k, bx1))
        items.append(["%.3f" % (f0 / moviesubs.FPS), "%.3f" % (f1 / moviesubs.FPS), "",
                      {"parts": parts, "scroll": True, "_line": int(k)}])
    c = spec["card"]
    x0, y0, x1, y1 = c["jp"]
    rows = [moviesubs.clean(t) for t in c["text"]]
    w = max(moviesubs.width(t, table) for t in rows)
    mid = (y0 + y1) / 2
    top = mid - len(rows) * moviesubs.LINE           # TV lines: rows LINE field rows apart, centred on the card
    parts = [["box", x0 - 8, int((top - 2) // 2), max(x1, x0 + w) + 8, int(math.ceil((top + 2 * moviesubs.LINE * len(rows) + 6) / 2))]]
    for k, t in enumerate(rows):
        parts.append(["text", x0, int(round((top + 2 * moviesubs.LINE * k + 2 * moviesubs.LINE / 2 - CAP) / 2)), t])
    items.append(["%.3f" % (c["start"] / moviesubs.FPS), "%.3f" % (c["end"] / moviesubs.FPS), "", {"parts": parts}])
    out = {"_notes": "made by tools/credits.py from script/credits_en.json: do not edit by hand",
           "MOV0000": items}
    json.dump(out, open(moviesubs.SUBS, "w", encoding="utf-8"), indent=1)
    print(len(items), "labels ->", moviesubs.SUBS)


if __name__ == "__main__":
    {"roll": roll, "make": make}[sys.argv[1]]()
