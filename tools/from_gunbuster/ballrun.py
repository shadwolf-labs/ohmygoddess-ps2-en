"""Test helper: play the sports-day ball race (map 28 event 111) from a save state by keeping the red ball
straight ahead and pushing forward, to reach the result screen. Usage: ballrun.py OUT SLOT [STEPS]."""
import os
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ps2"))
import pcsx2_ctl  # noqa: E402

out, slot = sys.argv[1], int(sys.argv[2])
steps = int(sys.argv[3]) if len(sys.argv) > 3 else 150
os.makedirs(out, exist_ok=True)
p = pcsx2_ctl.Pcsx2(os.path.join(HERE, "..", "test_j.iso"))
try:
    p.wait_ready()
    p.load_state(slot)
    time.sleep(2)
    for i in range(steps):
        f = os.path.join(out, "b%03d.png" % i)
        p.shot(f)
        a = np.asarray(Image.open(f).convert("RGB")).astype(int)
        h, w = a.shape[:2]
        red = (a[:, :, 0] > 170) & (a[:, :, 1] < 110) & (a[:, :, 2] < 80)
        red[: h // 2] = False                          # ignore the sky, banners and the robot's red top
        n = red.sum()
        if n < 1500:
            move = ("LUp", "LLeft")                     # ball lost: turn to look for it
        else:
            x = np.nonzero(red)[1].mean() / w
            move = ("LUp",) if 0.42 < x < 0.62 else (("LUp", "LLeft") if x <= 0.42 else ("LUp", "LRight"))
        vid = p.pine.read32(0x29EEFC)
        print(i, n, move, "voice", vid, flush=True)
        p.press(*move, hold=0.6, after=0.1)
        if i % 4 == 3:
            p.press("Circle", hold=0.1, after=0.1)
finally:
    p.stop()
