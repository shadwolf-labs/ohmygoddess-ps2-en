"""Wrapping and checks for the English (used by tools/build.py and by translators).

  python -X utf8 -I tools/fit.py script/en/NNN.json [...]     check translations against their batch

English is written without line breaks; wrap() breaks it into rows of at most ROW_PX pixels, measured with
the proportional letter widths of our font (tools/widths.json, tools/font.py; full-width characters and
button icons 22 px). The dialogue box takes 576 px (48 of the game's old fixed 12 px letters). A "\\n" the
translator writes is kept (only for headers such as the tutorial title). Codes take no room.
Checks: every id of the batch present; plain ASCII only; the Japanese codes kept, in order; rows fit.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROW = 48
ROW_PX = 576
WIDTHS = json.load(open(os.path.join(ROOT, "tools", "widths.json")))
# the renderer's codes (NOTES.md "Text"): colour #XXXX, pause/effect `NN / `e / `n, icon @+byte,
# size %NNN / %vNNN / %hNNN, colour ~0 / ~1, choice 08 z{a,b}
CODE = re.compile(r'#[0-9A-Fa-f]{4}|`\d+|`[a-z]|@.|%[vh]?\d{3}|~[01]|\x08z\{|\x08[a-z]|\x08.|[\x05\x07\x09\x0c]', re.S)


def codes(s):
    return [c for c in CODE.findall(s)]


def visible_len(s):
    n = 0
    for part in re.split(r'(' + CODE.pattern + r')', s, flags=re.S):
        if not part:
            continue
        if CODE.fullmatch(part):
            n += 2 if part.startswith("@") else 0
        else:
            n += len(part)
    return n


def px_len(s):
    n = 0
    for part in re.split(r'(' + CODE.pattern + r')', s, flags=re.S):
        if not part:
            continue
        if CODE.fullmatch(part):
            n += 22 if part.startswith("@") else 0
        else:
            n += sum(WIDTHS[ord(c)] if ord(c) < 0x80 else 22 for c in part)
    return n


def wrap(text, row=ROW_PX):
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            cand = word if not line else line + " " + word
            if px_len(cand) <= row or not line:
                line = cand
            else:
                out.append(line); line = word
        out.append(line)
    return "\n".join(out)


def max_rows(jp, kind):
    jr = jp.count("\n") + 1
    return max(jr, 3) if kind == "S" else max(jr, 4)


def check(k, jp, en):
    probs = []
    if en is None:
        return []                       # deliberately left as it is (not text, or a song)
    if en == "":
        return ["empty"]
    bad = "".join(c for c in CODE.sub("", en) if not ("\x20" <= c <= "\x7e" or c == "\n"))
    if bad:
        probs.append("not plain ASCII: %r" % bad)
    for c in ";$|<>~%#`@{}":             # the renderer reads these as codes (NOTES.md "Text")
        if CODE.sub("", en).count(c) > CODE.sub("", jp).count(c):
            probs.append("character %r is a game code: rephrase (e.g. ; -> ' - ', %% -> ' percent')" % c)
    if codes(jp) != codes(en):
        probs.append("codes differ: Japanese %r, English %r" % (codes(jp), codes(en)))
    w = wrap(en)
    rows = w.count("\n") + 1
    if rows > max_rows(jp, k[0]):
        probs.append("too long: %d rows (max %d)" % (rows, max_rows(jp, k[0])))
    return probs


def main(argv):
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    total = 0
    for p in argv:
        tr = json.load(open(p, encoding="utf-8"))
        batch = os.path.join(ROOT, "script", "batches", os.path.basename(p).replace(".json", ".tsv"))
        want = [l.split("\t")[0] for l in open(batch, encoding="utf-8", newline="").read().split("\n")[1:] if l]
        for k in want:
            if k not in tr:
                print("%s %s: missing" % (p, k)); total += 1
        for k, en in tr.items():
            if k.startswith("_"):
                continue
            if k not in ids:
                print("%s %s: unknown id" % (p, k)); total += 1; continue
            for pr in check(k, ids[k], en):
                print("%s %s: %s  | JP: %s | EN: %s" % (os.path.basename(p), k, pr, ids[k].replace("\n", " / "), en))
                total += 1
    print("%d problems" % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
