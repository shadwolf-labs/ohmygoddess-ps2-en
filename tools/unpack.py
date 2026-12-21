"""Unpack the game's archives: work/disc/X.BIN -> work/unpacked/X/NAME (PKv0 files unpacked, others as stored).

  python -X utf8 -I tools/unpack.py [DAT SCR EVT PRV GRP SND]      (default: all of them)
First extract the disc: python -I tools/ps2/disc_extract.py "Aa Megami-sama (Japan).iso" work/disc
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archive  # noqa: E402
import pk  # noqa: E402
from game import ROOT  # noqa: E402

ALL = ["DAT", "SCR", "EVT", "PRV", "GRP", "SND"]


def main(names):
    for a in names or ALL:
        data = open(os.path.join(ROOT, "work", "disc", a + ".BIN"), "rb").read()
        out = os.path.join(ROOT, "work", "unpacked", a)
        os.makedirs(out, exist_ok=True)
        n = 0
        for nm, off, sz in archive.entries(data):
            b = data[off:off + sz]
            if pk.is_packed(b):
                b = pk.decompress(b)
            with open(os.path.join(out, nm), "wb") as f:
                f.write(b)
            n += 1
        print(a, n, "files")


if __name__ == "__main__":
    main(sys.argv[1:])
