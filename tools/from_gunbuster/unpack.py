"""Unpack the game's .BIN archives (work/disc/NAME.BIN) into work/unpacked/NAME/NNNN.bin.
Entries that are not compressed (they don't decode to their packed size) are kept raw as NNNN.raw.

  python -X utf8 -I tools/unpack.py [NAME ...]     (default: SCR EVN EVN2 DAT EFC GRP MAP OBJ CHR PRV)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lz  # noqa: E402

ROOT = os.path.dirname(HERE)


def main(names):
    for name in names or "SCR EVN EVN2 DAT EFC GRP MAP OBJ CHR PRV".split():
        p = os.path.join(ROOT, "work", "disc", name + ".BIN")
        if not os.path.exists(p):
            print(name, "not extracted"); continue
        d = open(p, "rb").read()
        od = os.path.join(ROOT, "work", "unpacked", name)
        os.makedirs(od, exist_ok=True)
        packed = raw = 0
        for i, (off, size) in enumerate(lz.archive_entries(d)):
            if size == 0:
                continue
            try:
                out, end = lz.decompress(d, off)
                good = 0 < end - off <= size + 4 and out
            except (IndexError, ValueError):
                good = False
            if good:
                open(os.path.join(od, "%04d.bin" % i), "wb").write(out); packed += 1
            else:
                open(os.path.join(od, "%04d.raw" % i), "wb").write(d[off:off + size]); raw += 1
        print("%-5s %d unpacked, %d raw" % (name, packed, raw))


if __name__ == "__main__":
    main(sys.argv[1:])
