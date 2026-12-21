r"""Draft list of voice clips that need subtitles (tools/voicesubs.py) from Whisper.

Clips: the voice files no text points to (work/asr/voices_notext2.json, from tools/voice_extract.py and the
DAT/EVN/SCR voice records). Whisper JSON in work/asr/voices. A clip whose words match a line that has text
(an alternate take) is marked "TEXT Sxxxxx" and gets no subtitle.

  python -X utf8 -I tools/voice_draft.py   -> work/asr/voices/draft.txt  (FILE|length|jp|note)
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT  # noqa: E402

ASR = os.path.join(ROOT, "work", "asr", "voices")
PUNCT = re.compile(r"[\s、。，．・…‥！？!?「」『』（）()～ー〜―─\-…\.,'\"`#@0-9A-Za-z/<>%~$|;{}\[\]_\\]+")


def norm(s):
    s = re.sub(r"`n|`\d+|#[0-9A-Fa-f]{4}|\x08.", "", s)
    return PUNCT.sub("", s)


def grams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def main():
    todo = json.load(open(os.path.join(ROOT, "work", "asr", "voices_notext2.json")))
    lengths = json.load(open(os.path.join(ROOT, "work", "audio", "voices", "list.json")))
    lines = []
    for f in glob.glob(os.path.join(ROOT, "script", "batches", "*.tsv")):
        for l in open(f, encoding="utf-8").read().splitlines()[1:]:
            p = l.split("\t")
            if len(p) > 2:
                n = norm(p[2].replace(" / ", ""))
                if len(n) >= 2:
                    lines.append((p[0], n, grams(n)))
    index = {}
    for k, (_, _, g) in enumerate(lines):
        for x in g:
            index.setdefault(x, []).append(k)
    out, counts = [], {"sub": 0, "text": 0, "empty": 0}
    for v in todo:
        p = os.path.join(ASR, "%d.json" % v)
        if not os.path.exists(p):
            continue
        jp = "".join(s["text"] for s in json.load(open(p, encoding="utf-8"))["segments"]).strip()
        n = norm(jp)
        note = ""
        if len(n) < 2:
            note, kind = "EMPTY", "empty"
        else:
            g = grams(n)
            hits = {}
            for x in g:
                for k in index.get(x, ()):
                    hits[k] = hits.get(k, 0) + 1
            best, score = None, 0
            for k, c in hits.items():
                sc = c / len(g | lines[k][2])
                if sc > score:
                    best, score = k, sc
            need = 0.8 if len(n) < 8 else (0.45 if len(n) >= 12 else 0.6)
            if best is not None and score >= need:
                note, kind = "TEXT %s %.2f" % (lines[best][0], score), "text"
            else:
                kind = "sub"
        counts[kind] += 1
        out.append("%d|%.2f|%s|%s" % (v, lengths[str(v)], jp.replace("|", " "), note))
    open(os.path.join(ASR, "draft.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("%d clips: %s" % (len(out), counts))


if __name__ == "__main__":
    main()
