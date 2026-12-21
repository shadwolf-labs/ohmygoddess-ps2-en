"""Program (SLPS_257.43) patches. See NOTES.md "Program patches". Each site's original bytes are checked first.

1. Proportional English letters: the renderer FUN_00121028 advances a single-byte character by
   size * 23 / 200 (about 11.5 px) at 0x1216C0/0x1216C4 ("b 0x121690; li t7, 23"). We jump to our code
   instead, which takes t7 = WIDTH2[byte] (2 x the width in pixels, tools/widths.json) for the byte just read
   (the text pointer is kept at 160(sp), already past the byte) and sets t6 = 200 as the original path did.
2. Our code + table live in the PKv1 decoder's helpers (0x1BC298-0x1BC3CC) and decoder (0x1BC3D0-0x1BC588):
   reached only for files starting "PKv1", which no file on the disc does; the dispatcher's PKv1 branch at
   0x1BBF24 is turned into a nop so they can never run (a PKv1 file would then just not unpack).

apply(elf bytes, widths) -> patched bytes.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
from mipsasm import assemble  # noqa: E402

BASE, FOFF = 0x100000, 0x1000
CAVE, CAVE_END = 0x1BC298, 0x1BC588
SITES = {
    0x1216C0: (0x1000FFF3, None),     # b 0x121690   -> j cave
    0x1216C4: (0x240F0017, 0),        # li t7, 23    -> nop
    0x1BBF24: (0x11AF001C, 0),        # beq t5, t7, PKv1 decoder -> nop
}


def word(b, a):
    return struct.unpack_from("<I", b, a - BASE + FOFF)[0]


def put(b, a, w):
    struct.pack_into("<I", b, a - BASE + FOFF, w)


def cave_code(widths):
    src = """
        lw t7, 160(sp)
        lbu t7, -1(t7)
        lui t6, %hi(TABLE)
        addu t7, t7, t6
        lbu t7, %lo(TABLE)(t7)
        j 0x121690
        addiu t6, zero, 200
    TABLE:
    """ + "\n".join(".byte " + ", ".join(str(min(255, 2 * w)) for w in widths[i:i + 16]) for i in range(0, 256, 16))
    code, labels = assemble(src, CAVE, ee=True)
    assert CAVE + len(code) <= CAVE_END, "cave too small"
    return code


def apply(elf, widths):
    b = bytearray(elf)
    for a, (orig, _) in SITES.items():
        if word(b, a) != orig:
            raise ValueError("unexpected program bytes at %x: %08x" % (a, word(b, a)))
    code = cave_code(widths)
    b[CAVE - BASE + FOFF:CAVE - BASE + FOFF + len(code)] = code
    put(b, 0x1216C0, (2 << 26) | (CAVE >> 2))          # j CAVE
    put(b, 0x1216C4, 0)
    put(b, 0x1BBF24, 0)
    return bytes(b)


if __name__ == "__main__":
    from game import local_path
    elf = open(local_path("SLPS_257.43"), "rb").read()
    w = json.load(open(os.path.join(HERE, "widths.json")))
    new = apply(elf, w)
    print("patched", sum(1 for i in range(len(elf)) if elf[i] != new[i]), "bytes")
    os.system('python -I "%s" - 1bc298 1bc2c0' % os.path.join(HERE, "ps2", "mipsdis.py")) if False else None
