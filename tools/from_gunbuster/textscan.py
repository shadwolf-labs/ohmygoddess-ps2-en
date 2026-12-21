"""List every Japanese text string in the unpacked archives (work/unpacked/ARC/NNNN.bin, made by
tools/unpack.py): zero-ended Shift-JIS strings with at least one kana or kanji.
Writes work/text_scan.tsv (archive, file, offset, length, text) and prints totals.

  python -X utf8 -I tools/textscan.py [ARC ...]      (default: SCR DAT EVN EVN2 EFC)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# one character: a 2-byte Shift-JIS code, printable ASCII, half-width kana, or a line break
CHAR = rb'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e\x0a\xa1-\xdf])'
PAT = re.compile(CHAR + rb'{2,}(?=[\x00\x08])')   # script lines end with 0x08, others with 0
JP = re.compile(r'[぀-ヿ一-鿿]')


def scan(path):
    b = open(path, "rb").read()
    for m in PAT.finditer(b):
        s = m.group()
        try:
            t = s.decode("cp932")
        except UnicodeDecodeError:
            continue
        # must start at a string boundary and hold real Japanese (at least 2 kana/kanji)
        if m.start() and b[m.start() - 1] not in (0,):
            # allow strings that follow other bytes only if mostly Japanese
            if len(JP.findall(t)) < max(2, len(t) // 2):
                continue
        if len(JP.findall(t)) >= 2:
            yield m.start(), len(s), t


def main(argv):
    arcs = argv or ["SCR", "DAT", "EVN", "EVN2", "EFC"]
    out = open(os.path.join(ROOT, "work", "text_scan.tsv"), "w", encoding="utf-8")
    out.write("archive\tfile\toffset\tbytes\ttext\n")
    allu = set()
    for a in arcs:
        d = os.path.join(ROOT, "work", "unpacked", a)
        n = chars = 0
        uniq = set()
        for f in sorted(os.listdir(d)):
            for off, ln, t in scan(os.path.join(d, f)):
                out.write("%s\t%s\t%06X\t%d\t%s\n" % (a, f[:-4], off, ln, t.replace("\n", "\\n")))
                n += 1; chars += len(t); uniq.add(t)
        allu |= uniq
        print("%-5s strings %6d  chars %8d  | distinct %6d  chars %7d" % (
            a, n, chars, len(uniq), sum(len(t) for t in uniq)))
    print("all   distinct strings %d, characters %d, lines %d" % (
        len(allu), sum(len(t) for t in allu), sum(t.count("\n") + 1 for t in allu)))


if __name__ == "__main__":
    main(sys.argv[1:])
