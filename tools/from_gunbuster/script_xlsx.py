r"""The whole script in one workbook: script/Gunbuster_script.xlsx (not in git: game text).
Sheets: Text (every scene and data line: id, where used, Japanese, English), Movies (movie, times, Japanese
heard by Whisper, English), Movie text (hand-placed: cards, windows, credits), Voices (clips with no text),
Pictures (file, English), Signs (3D-world textures and school-gate pictures: texture, box, English).

  python -X utf8 tools/script_xlsx.py
"""
import glob
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT  # noqa: E402

S = os.path.join(ROOT, "script")


def cell(v):
    """Game control codes (\x08 ...) shown as {x08}: worksheets refuse them."""
    if not isinstance(v, str):
        return v
    return "".join("{x%02x}" % ord(c) if ord(c) < 32 and c not in "\n\t" else c for c in v)


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "Text"
    ws.append(["id", "where used", "Japanese", "English", "batch"])
    en = {}
    for f in sorted(glob.glob(os.path.join(S, "en", "*.json"))):
        for k, v in json.load(open(f, encoding="utf-8")).items():
            if not k.startswith("_"):
                en[k] = (v, os.path.basename(f)[:3])
    n = 0
    for f in sorted(glob.glob(os.path.join(S, "batches", "*.tsv"))):
        for line in open(f, encoding="utf-8").read().splitlines()[1:]:
            if not line.strip():
                continue
            i, ctx, jp = (line.split("\t") + ["", ""])[:3]
            e, b = en.get(i, ("", ""))
            ws.append([cell(i), cell(ctx), cell(jp.replace("\\n", "\n")), cell(e), b])
            n += 1
    mv = wb.create_sheet("Movies")
    mv.append(["movie", "start (s)", "end (s)", "Japanese (heard)", "English"])
    data = json.load(open(os.path.join(S, "movies.json"), encoding="utf-8"))
    extra = json.load(open(os.path.join(S, "movies_extra.json"), encoding="utf-8"))
    m = 0
    for name, items in data.items():
        if name.startswith("_"):
            continue
        for it in items:
            opt = it[3] if len(it) > 3 else {}
            if "jp" in opt:
                mv.append([name, it[0], it[1], opt["jp"], it[2]])
                m += 1
    mt = wb.create_sheet("Movie text")
    mt.append(["movie", "start (s)", "end (s)", "English (over burned-in Japanese)"])
    for name, items in extra.items():
        if name.startswith("_"):
            continue
        for it in items:
            opt = it[3] if len(it) > 3 else {}
            text = it[2] or " / ".join(q[3] for q in opt.get("parts", []) if q[0] == "text")
            mt.append([name, it[0], it[1], text])
    vo = wb.create_sheet("Voices")
    vo.append(["voice file", "Japanese (heard)", "English (subtitle, no text on screen)", "where"])
    vsrc = os.path.join(S, "voices_en.txt")
    if os.path.exists(vsrc):
        for line in open(vsrc, encoding="utf-8").read().splitlines():
            if line and not line.startswith("#"):
                f, jp, en = line.split("|", 2)
                vo.append([int(f), jp, en.replace(" || ", "\n"),
                           "GRP sound (Buster Voice)" if int(f) < 1000 else "voice bank"])
    pc = wb.create_sheet("Pictures")
    pc.append(["section", "GRP file", "English"])
    pics = json.load(open(os.path.join(S, "pictures.json"), encoding="utf-8"))
    for sec, v in pics.items():
        if isinstance(v, dict):
            for k, e in v.items():
                pc.append([sec, k, json.dumps(e, ensure_ascii=False) if not isinstance(e, str) else e])
        elif isinstance(v, str) and not sec.startswith("_"):
            pc.append([sec, "", v])
    sg = wb.create_sheet("Signs")
    sg.append(["texture", "box x0 y0 x1 y1", "English (painted over the Japanese; see tools/signs.py view)"])
    ssrc = os.path.join(S, "signs.json")
    if os.path.exists(ssrc):
        for key, items in json.load(open(ssrc, encoding="utf-8")).items():
            for it in items:
                if isinstance(it, list) and len(it) >= 5 and it[4]:
                    sg.append([key, " ".join(str(v) for v in it[:4]), it[4]])
    for sh, widths in ((sg, (12, 18, 80)), (ws, (9, 34, 60, 60, 6)), (mv, (9, 8, 8, 60, 60)), (mt, (9, 8, 8, 70)), (vo, (10, 60, 70)), (pc, (12, 9, 90))):
        for col, w in zip("ABCDE", widths):
            sh.column_dimensions[col].width = w
        for row in sh.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in sh[1]:
            c.font = Font(bold=True)
        sh.freeze_panes = "A2"
    out = os.path.join(S, "Gunbuster_script.xlsx")
    wb.save(out)
    print("%s: %d text lines, %d movie lines" % (out, n, m))


if __name__ == "__main__":
    main()
