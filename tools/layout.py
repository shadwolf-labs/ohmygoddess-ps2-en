"""Sprite layouts (*L files in GRP): u16 640, u16 448, u32 0, then 28-byte records:
u16 flag, u16 sheet, u16 id, i16 x, i16 y, u16 src_w, u16 src_h, u16 u, u16 v, u16 dst_w, u16 dst_h, u16 ?, u8 rgba[4].
  records(b) -> [dict]
  python -X utf8 tools/layout.py NAME...    (prints the source rectangles per sheet)
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pk  # noqa: E402

F = ("flag", "sheet", "id", "x", "y", "sw", "sh", "u", "v", "dw", "dh", "z")


def records(b):
    if b[:4] == b"PKv0":
        b = pk.decompress(b)
    out = []
    for o in range(8, len(b) - 27, 28):
        v = struct.unpack_from("<HHHhhHHHHHHH", b, o)
        d = dict(zip(F, v))
        d["rgba"] = tuple(b[o + 24:o + 28])
        out.append(d)
    return out


if __name__ == "__main__":
    for n in sys.argv[1:]:
        b = open(os.path.join(HERE, "..", "work", "unpacked", "GRP", n), "rb").read()
        r = records(b)
        print(n, len(r), "records; sheets", sorted(set(d["sheet"] for d in r)))
        for d in r:
            print("  sheet %d src %d,%d %dx%d -> screen %d,%d %dx%d" % (d["sheet"], d["u"], d["v"], d["sw"], d["sh"], d["x"], d["y"], d["dw"], d["dh"]))
