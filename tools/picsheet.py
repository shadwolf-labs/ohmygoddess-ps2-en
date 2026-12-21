"""Contact sheets of SGTX pictures: python -X utf8 tools/picsheet.py OUTPREFIX REGEX [thumb]  -> OUTPREFIX_N.png"""
import os, re, sys, math
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sgtx  # noqa: E402
g = os.path.join(HERE, "..", "work", "unpacked", "GRP")
out, rx = sys.argv[1], re.compile(sys.argv[2]); T = int(sys.argv[3]) if len(sys.argv) > 3 else 180
names = [n for n in sorted(os.listdir(g)) if rx.search(n)]
ims = []
for n in names:
    b = open(os.path.join(g, n), "rb").read()
    if not sgtx.info(b):
        continue
    im = sgtx.decode(b); bg = Image.new("RGBA", im.size, (60, 60, 90, 255)); bg.alpha_composite(im)
    bg = bg.convert("RGB"); bg.thumbnail((T, T)); ims.append((n, bg))
C, R = 6, 5
for p in range(math.ceil(len(ims) / (C * R))):
    page = ims[p * C * R:(p + 1) * C * R]
    s = Image.new("RGB", (C * T, R * (T + 12)), "black"); d = ImageDraw.Draw(s)
    for i, (n, im) in enumerate(page):
        x, y = (i % C) * T, (i // C) * (T + 12); s.paste(im, (x, y)); d.text((x + 2, y + T), n, fill="yellow")
    s.save("%s_%d.png" % (out, p))
print(len(ims), "pictures,", math.ceil(len(ims) / (C * R)), "pages")
