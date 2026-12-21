"""Map the scene-bundle parts to the archive files they copy, and find parts with Japanese text.
Writes work/mcb_map.tsv: block, part, type, slot, packed size, unpacked size, sha1, same-as (ARC/NNNN or -),
japanese strings. Types 1-4 (models, textures, motion) are sampled only (--all for every part).

  python -X utf8 -I tools/mcbmap.py [--all]
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import lz, mcb, ps2disc  # noqa: E402
from game import ORIGINAL, ROOT  # noqa: E402

JP = re.compile(rb'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]){3,}')


def main(argv):
    every = "--all" in argv
    known = {}
    for arc in os.listdir(os.path.join(ROOT, "work", "unpacked")):
        d = os.path.join(ROOT, "work", "unpacked", arc)
        for f in os.listdir(d):
            h = hashlib.sha1(open(os.path.join(d, f), "rb").read()).hexdigest()
            known.setdefault(h, "%s/%s" % (arc, f[:4]))
    ents = mcb.index(open(os.path.join(ROOT, "work", "disc", "MCB0.BLN"), "rb").read())
    out = open(os.path.join(ROOT, "work", "mcb_map.tsv"), "w")
    out.write("block\tpart\ttype\tslot\tpacked\tunpacked\tsha1\tsame_as\tjp\n")
    seen_types = {}
    with ps2disc.DiscImage(ORIGINAL) as d:
        e = [x for x in d.walk() if x.path == "/MCB1.BLN"][0]
        for o, z, k in ents:
            b = d.read(e, o, z)
            for n, (t, info, off, slot) in enumerate(mcb.parts(b)):
                if t in (1, 2, 3, 4) and not every:
                    seen_types[t] = seen_types.get(t, 0) + 1
                    if seen_types[t] % 50:
                        continue
                try:
                    u, end = lz.decompress(b, off)
                    packed = end - off
                except (IndexError, ValueError):
                    u, packed = b"", -1
                h = hashlib.sha1(u).hexdigest()
                jp = 0
                for m in JP.finditer(u):
                    try:
                        m.group().decode("cp932"); jp += 1
                    except UnicodeDecodeError:
                        pass
                out.write("%x\t%d\t%x\t%x\t%d\t%d\t%s\t%s\t%d\n" % (
                    k, n, t, slot, packed, len(u), h[:16], known.get(h, "-"), jp))
    print("done")


if __name__ == "__main__":
    main(sys.argv[1:])
