"""Is a routine really unused? Looks for its address stored as data, or built in code (lui+addiu/ori), and jal/j.

  python -X utf8 -I tools/unused.py ADDR [ADDR ...]     (hex)
"""
import struct
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from game import local_path

b = open(local_path("SLPS_257.43"), "rb").read()
BASE, OFF = 0x100000, 0x1000
words = struct.unpack_from("<%dI" % ((len(b) - OFF) // 4), b, OFF)


def refs(a):
    res = []
    for i, w in enumerate(words):
        at = BASE + 4 * i
        if w == a:
            res.append(("data", hex(at)))
        op = w >> 26
        if op in (2, 3) and (w & 0x3FFFFFF) << 2 == a:
            res.append(("j/jal", hex(at)))
        if op == 0xF:                                   # lui rt, hi: look at the next 8 instructions
            rt, hi = (w >> 16) & 31, w & 0xFFFF
            for k in range(1, 9):
                if i + k >= len(words):
                    break
                w2 = words[i + k]
                if (w2 >> 21) & 31 == rt and (w2 >> 26) in (9, 0xD):
                    lo = w2 & 0xFFFF
                    v = (hi << 16) + (lo - 0x10000 if (w2 >> 26) == 9 and lo & 0x8000 else lo)
                    if v & 0xFFFFFFFF == a:
                        res.append(("lui+lo", hex(at)))
    return res


for a in sys.argv[1:]:
    print(a, refs(int(a, 16)))
