"""The scene bundles: MCB0.BLN (index) + MCB1.BLN (blocks). See NOTES.md "Scene bundles".

MCB0: 16-byte header, then 12-byte records (offset, size, id) into MCB1, ended by a zero size.
A block is a chain of parts: u32 type, u32 info, u32 slot, then `slot` bytes (the part's data, packed with
tools/lz.py). info runs on from part to part (info + slot = next info). A part of type 0x7FFF ends the list;
whatever follows it is kept unchanged.

  python -X utf8 -I tools/mcb.py list            -> work/mcb_parts.tsv (block id, part, type, info, offset, slot)
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
ROOT = os.path.dirname(HERE)


def index(mcb0):
    res = []
    for i in range(0x10, len(mcb0) - 11, 12):
        o, z, k = struct.unpack_from("<3I", mcb0, i)
        if z == 0:
            break
        res.append((o, z, k))
    return res


def parts(block):
    """[(type, info, offset of data, slot)] of one block."""
    res, p = [], 0
    while p + 12 <= len(block):
        t, info, slot = struct.unpack_from("<3I", block, p)
        if t == 0x7FFF:          # end of the part list; the rest of the block is kept as it is
            break
        if slot == 0 and t == 0 and info == 0:
            break
        if p + 12 + slot > len(block):
            raise ValueError("part at 0x%x runs past the block (slot 0x%x)" % (p, slot))
        res.append((t, info, p + 12, slot))
        p += 12 + slot
    return res


def build(plist):
    """Block bytes from [(type, info, data)]: each slot = data padded to the next 0x800 boundary of the block."""
    out = bytearray()
    for t, info, data in plist:
        start = len(out) + 12
        end = start + len(data)
        end += -end % 0x800
        out += struct.pack("<3I", t, info, end - start) + data + bytes(end - start - len(data))
    return bytes(out)


def main(argv):
    import ps2disc
    from game import ORIGINAL
    if argv[:1] != ["list"]:
        print(__doc__); return 2
    ents = index(open(os.path.join(ROOT, "work", "disc", "MCB0.BLN"), "rb").read())
    out = open(os.path.join(ROOT, "work", "mcb_parts.tsv"), "w")
    out.write("block\tpart\ttype\tinfo\toffset\tslot\n")
    bad = 0
    with ps2disc.DiscImage(ORIGINAL) as d:
        e = [x for x in d.walk() if x.path == "/MCB1.BLN"][0]
        for o, z, k in ents:
            b = d.read(e, o, z)
            try:
                for n, (t, info, off, slot) in enumerate(parts(b)):
                    out.write("%x\t%d\t%x\t%x\t%x\t%x\n" % (k, n, t, info, off, slot))
            except ValueError as x:
                bad += 1; print(hex(k), x)
    print(len(ents), "blocks,", bad, "not parsed")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
