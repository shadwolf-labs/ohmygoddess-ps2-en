"""Find the labels (ink clusters) in a picture and draw numbered boxes: work/png/boxes_NAME.png + printed list.
  python -X utf8 tools/picboxes.py NAME [gap_x] [gap_y]
"""
import sys
import numpy as np
from PIL import Image, ImageDraw

name = sys.argv[1]
gx = int(sys.argv[2]) if len(sys.argv) > 2 else 6
gy = int(sys.argv[3]) if len(sys.argv) > 3 else 1
im = Image.open("work/png/ui/%s.png" % name)
arr = np.array(im).astype(int)
cols, cnt = np.unique(arr.reshape(-1, 4), axis=0, return_counts=True)
bgc = cols[cnt.argmax()]
a = (np.abs(arr - bgc).sum(2) > 40) & (arr[:, :, 3] > 20)
H, W = a.shape
m = np.zeros_like(a)
ys, xs = np.nonzero(a)
for dy in range(-gy, gy + 1):
    for dx in range(-gx, gx + 1):
        yy, xx = np.clip(ys + dy, 0, H - 1), np.clip(xs + dx, 0, W - 1)
        m[yy, xx] = True
seen = np.zeros_like(m)
boxes = []
for y in range(H):
    for x in range(W):
        if m[y, x] and not seen[y, x]:
            st = [(y, x)]; seen[y, x] = True; x0 = x1 = x; y0 = y1 = y
            while st:
                cy, cx = st.pop()
                x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True; st.append((ny, nx))
            boxes.append((max(0, x0 + gx), max(0, y0 + gy), min(W, x1 + 1 - gx), min(H, y1 + 1 - gy)))
boxes.sort(key=lambda b: (b[1] // 8, b[0]))
bg = Image.new("RGBA", im.size, (40, 40, 60, 255)); bg.alpha_composite(im)
big = bg.convert("RGB").resize((im.width * 2, im.height * 2), Image.NEAREST)
d = ImageDraw.Draw(big)
for i, (x0, y0, x1, y1) in enumerate(boxes):
    d.rectangle((x0 * 2, y0 * 2, x1 * 2 - 1, y1 * 2 - 1), outline=(255, 255, 0))
    d.text((x0 * 2 + 1, y0 * 2), str(i), fill=(0, 255, 0))
    print(i, (x0, y0, x1, y1))
big.save("work/png/boxes_%s.png" % name)
