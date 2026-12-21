"""Wrapping and checks for the English (used by tools/build.py and by translators).

  python -X utf8 -I tools/fit.py script/en/NNN.json [...]     check translations against script/ids.json

English is written without line breaks; wrap() breaks it into rows measured with our proportional letter
widths (tools/widths.json; full-width characters 22 px, \\tNN button icons 24 px). Codes take no room.
  S (dialogue):  rows of ROW_S px (the box from x 104 to the voice icon at x 536), at most 3 rows.
  D (data text): rows as wide as the widest Japanese row (at least 240 px); at most the Japanese rows + 1.
                 A "\\n" the translator writes after a header (#XXXX[...]#8888) is kept.
  F / P (fixed fields in records / the program): at most "max" bytes; multi-row texts wrap like D, rows
                 at most the Japanese rows.
Checks: every id present; plain ASCII; no characters the game reads as codes; the Japanese codes kept in order.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROW_S = 426
# the event box ('w04): row 1 runs to the box's right edge, row 2 stops before the voice icon (x 536)
ROWS_W04 = [515, 424]
# the hint bubble beside a portrait ('w01, in the stages): 3 rows, the voice icon on row 3 (captures/t5)
ROWS_W01 = [255, 255, 220]
WIDTHS = json.load(open(os.path.join(ROOT, "tools", "widths.json")))
CODE = re.compile(r'#[0-9A-Fa-f]{4}|\t\d\d|\^\d')
FORBIDDEN = set("#<>;|^`~{}\\@$%_")
ALIAS = {"!": 0xA1, "'": 0xA2}


def codes(s):
    return CODE.findall(s)


def px_len(s):
    n = 0
    for part in re.split(r'(' + CODE.pattern + r')', s):
        if not part:
            continue
        if CODE.fullmatch(part):
            n += 24 if part.startswith("\t") else 0
        else:
            for c in part:
                o = ord(c)
                n += WIDTHS[ALIAS.get(c, o)] + (c != " ") if o < 0x80 else 22   # +1: the renderer's own
    return n


def wrap(text, row):
    """row: one width for every row, or a list (the last one repeats)."""
    rows = row if isinstance(row, list) else [row]
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            cand = word if not line else line + " " + word
            if px_len(cand) <= rows[min(len(out), len(rows) - 1)] or not line:
                line = cand
            else:
                out.append(line)
                line = word
        out.append(line)
    return "\n".join(out)


def jp_rows(jp):
    return jp.split("\n")


HELP_PX = 680     # help bars (DAT STR_HLPS): one right-aligned row, as wide as the widest Japanese bar
_help = None


def help_bars():
    global _help
    if _help is None:
        import json
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "script", "ids.json")
        ids = json.load(open(p, encoding="utf-8"))
        _help = {e["jp"] for e in ids.values() if any("STR_HLPS" in w for w in e["where"])}
    return _help


def row_px(kind, jp, prefix=""):
    if kind == "S":
        return ROWS_W04 if "'w04" in prefix else ROWS_W01 if "'w01" in prefix else ROW_S
    if kind == "D" and jp in help_bars():
        return HELP_PX
    w = max(240, max(px_len(r) for r in jp_rows(jp)))
    if kind == "D" and jp[:2] in ("の\n", "に\n") and "メモリーカード" in jp:
        # memory card messages follow D00072 "MEMORY CARD slot N" on the same row (in English)
        return [w - px_len("MEMORY CARD slot 1"), w]
    return w


def max_rows(kind, jp, prefix=""):
    n = len(jp_rows(jp))
    if kind == "D" and jp in help_bars():
        return n
    if kind == "S":
        return 2 if "'w04" in prefix else max(3, n)
    if kind == "D":
        return n + 1
    return n


def layout(kind, jp, en, prefix=""):
    """English as the game will get it (rows wrapped), without the prefix code."""
    if kind in "FP" and "\n" not in jp:
        return en
    return wrap(en, row_px(kind, jp, prefix))


def encode(s):
    return bytes(ALIAS[c] if c in ALIAS else ord(c) for c in s)


def check(k, e, en):
    probs = []
    jp, kind = e["jp"], e["kind"]
    if en is None:
        return []
    if en == "":
        return ["empty"]
    plain = CODE.sub("", en)
    bad = "".join(c for c in plain if not ("\x20" <= c <= "\x7e" or c == "\n"))
    if bad:
        probs.append("not plain ASCII: %r" % bad)
    fb = "".join(sorted(set(c for c in plain if c in FORBIDDEN)))
    if fb:
        probs.append("characters the game reads as codes: %r" % fb)
    if codes(jp) != codes(en):
        probs.append("codes differ: Japanese %s, English %s" % (codes(jp), codes(en)))
    if "\n" in en and kind == "S":
        probs.append("no line breaks in dialogue (the build wraps)")
    pre = e.get("prefix", "")
    out = layout(kind, jp, en, pre)
    rows = out.split("\n")
    if len(rows) > max_rows(kind, jp, pre):
        probs.append("too long: %d rows (max %d) - shorten" % (len(rows), max_rows(kind, jp, pre)))
    w = row_px(kind, jp, pre)
    w = max(w) if isinstance(w, list) else w
    for r in rows:
        if px_len(r) > w and " " not in r.strip():
            probs.append("a word wider than the row: %r" % r)
    if e.get("max") and len(encode(out)) > e["max"]:
        probs.append("too long: %d bytes, the field holds %d - shorten" % (len(encode(out)), e["max"]))
    return probs


def main(argv):
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    total = 0
    for p in argv:
        en = json.load(open(p, encoding="utf-8"))
        batch = os.path.splitext(os.path.basename(p))[0]
        bt = os.path.join(ROOT, "script", "batches", batch + ".tsv")
        want = [l.split("\t")[0] for l in open(bt, encoding="utf-8").read().splitlines()[1:]] if os.path.exists(bt) else []
        for k in want:
            if k not in en:
                print("%s: missing" % k)
                total += 1
        for k, v in en.items():
            if k.startswith("_"):
                continue
            if k not in ids:
                print("%s: unknown id" % k)
                total += 1
                continue
            for pr in check(k, ids[k], v):
                print("%s: %s" % (k, pr))
                total += 1
    print("%d problems" % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
