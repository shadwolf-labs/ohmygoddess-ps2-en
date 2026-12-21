r"""Where the movies show text of their own: frames at 10 a second (ffmpeg, 320 x 224) scanned for
(a) bright pixels in the bottom black bar (a game message window filmed into a preview, captions) and
(b) the dark "next time" card. Prints time ranges per movie -> work/movies/scan.json.

  python -X utf8 tools/movie_scan.py [NAME ...]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import movie_audio  # noqa: E402
import pss  # noqa: E402
from game import ROOT  # noqa: E402

FPS = 10


def ranges(flags):
    out, start = [], None
    for i, f in enumerate(flags + [False]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append([round(start / FPS, 1), round(i / FPS, 1)])
            start = None
    return out


def main(argv):
    ff = shutil.which("ffmpeg")
    res = {}
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "work")) as d:
        for name, data in movie_audio.movies(set(argv) or None):
            src = os.path.join(d, "v.m2v")
            open(src, "wb").write(pss.split(data)[0])
            fd = os.path.join(d, "f")
            shutil.rmtree(fd, ignore_errors=True)
            os.makedirs(fd)
            subprocess.run([ff, "-loglevel", "quiet", "-i", src, "-vf", "fps=%d,scale=320:224" % FPS,
                            os.path.join(fd, "%05d.png")])
            files = sorted(os.listdir(fd))
            bar, card = [], []
            for f in files:
                a = np.asarray(Image.open(os.path.join(fd, f)).convert("L")).astype(int)
                bot = a[186:216, 4:316]
                bar.append(int((bot > 170).sum()) > 25)
                mid = a[30:180]
                card.append(mid.mean() < 40 and int((a[80:120, 20:160] > 200).sum()) > 80
                            and int((a[30:75] > 60).sum()) < 30 and int((a[125:180] > 60).sum()) < 30)
            res[name] = {"bar": ranges(bar), "card": ranges(card), "len": round(len(files) / FPS, 1)}
            print(name, res[name])
    out = os.path.join(ROOT, "work", "movies", "scan.json")
    old = json.load(open(out)) if os.path.exists(out) else {}
    old.update(res)
    json.dump(old, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
