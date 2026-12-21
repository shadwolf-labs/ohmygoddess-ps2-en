r"""The whole script in one workbook: script/OMG_script.xlsx (not in git: game text).
Sheets: Text (every line: id, kind, speaker / where used, Japanese, English as built), Pictures (picture file,
English lettering), Names (glossary terms from docs/GLOSSARY.md are in the docs, not repeated here).

  python -X utf8 tools/script_xlsx.py
"""
import json
import os
import re
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import texttable  # noqa: E402
from game import ROOT  # noqa: E402

SPEAKERS = {"KE": "Keiichi", "BE": "Belldandy", "UL": "Urd", "SK": "Skuld", "HI": "Hild", "MA": "Mara",
            "GI": "Spirit of the Silver Watch", "PE": "Peorth", "LI": "Lind", "TR": "Troubadour",
            "CH": "Chihiro", "TA": "Tamiya", "OH": "Otaki", "HA": "Sora", "ME": "Megumi", "BA": "Banpei"}
KINDS = {"S": "dialogue", "D": "data text", "F": "name field", "P": "program text"}


def cell(v):
    if not isinstance(v, str):
        return v
    return "".join("{x%02x}" % ord(c) if ord(c) < 32 and c not in "\n" else c for c in v.replace("\t", "{tab}"))


def main():
    ids = texttable.ids()
    en = texttable.english()
    wb = Workbook()
    ws = wb.active
    ws.title = "Text"
    ws.append(["id", "kind", "speaker", "where", "Japanese", "English"])
    for k, e in ids.items():
        sp = ""
        m = re.search(r" M\w*?([A-Z]{2}) voice", e["ctx"])
        if e["kind"] == "S" and m:
            sp = SPEAKERS.get(m.group(1), m.group(1))
        ws.append([k, KINDS[e["kind"]], sp, cell(e["ctx"]), cell(e["prefix"] + e["jp"]), cell(en.get(k))])
    for col, w in zip("ABCDEF", (9, 12, 14, 34, 50, 60)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row[4:6]:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    wp = wb.create_sheet("Pictures")
    wp.append(["picture", "box", "English"])
    pics = json.load(open(os.path.join(ROOT, "script", "pictures.json"), encoding="utf-8"))
    for n, spec in pics.items():
        if n.startswith("_"):
            continue
        for b in spec["boxes"]:
            if b[4]:
                wp.append([n, "%d,%d-%d,%d" % tuple(b[:4]), b[4]])
    for col, w in zip("ABC", (12, 18, 60)):
        wp.column_dimensions[col].width = w
    out = os.path.join(ROOT, "script", "OMG_script.xlsx")
    wb.save(out)
    print(out, ws.max_row - 1, "lines,", wp.max_row - 1, "picture labels")


if __name__ == "__main__":
    main()
