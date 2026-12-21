r"""Draft subtitle timing from the Whisper transcripts (work/asr/movies/MOVxxxx.json, large-v3 with word
times): each segment split at sentence ends (and at commas when a piece runs long), so one subtitle is one
or two short sentences. Known Whisper inventions on silence/music are dropped.

  python -X utf8 -I tools/movie_draft.py            -> work/asr/movies/draft.txt  (MOV|n|start|end|Japanese)
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import ROOT  # noqa: E402

A = os.path.join(ROOT, "work", "asr", "movies")
BAD = re.compile(r"ご視聴|チャンネル登録|高評価|最初の文|つ目の文|字幕|次の動画|この動画|おやすみなさい|^早送り|戦闘シリーズ")
SKIP = {"MOV0060", "MOV0070", "MOV1000", "MOV2000", "MOV2010", "MOV2015", "MOV7000", "MOV7010"}   # no speech
MAX_CHARS = 34      # Japanese letters in one subtitle (about two English lines)
MAX_SEC = 6.5


def pieces(seg):
    words = seg.get("words") or [{"start": seg["start"], "end": seg["end"], "word": seg["text"]}]
    out, cur = [], []
    for w in words:
        cur.append(w)
        text = "".join(x["word"] for x in cur).strip()
        hard = re.search(r"[。！？!?]$", w["word"].strip())
        soft = re.search(r"[、,]$", w["word"].strip())
        long_ = len(text) > MAX_CHARS * 0.6 or cur[-1]["end"] - cur[0]["start"] > MAX_SEC * 0.6
        if hard or (soft and long_):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    # merge short neighbours
    merged = []
    for p in out:
        if merged:
            prev = merged[-1]
            t = "".join(x["word"] for x in prev + p)
            if (len(t) <= MAX_CHARS and p[-1]["end"] - prev[0]["start"] <= MAX_SEC
                    and (len("".join(x["word"] for x in p)) < 8 or prev[-1]["end"] - prev[0]["start"] < 1.2)):
                merged[-1] = prev + p
                continue
        merged.append(p)
    return [(p[0]["start"], p[-1]["end"], "".join(x["word"] for x in p).strip()) for p in merged]


def main():
    lines = []
    for f in sorted(glob.glob(os.path.join(A, "MOV*.json"))):
        name = os.path.basename(f)[:-5]
        if name in SKIP:
            continue
        segs = json.load(open(f, encoding="utf-8"))["segments"]
        subs = []
        for s in segs:
            if not s["text"].strip() or BAD.search(s["text"]):
                continue
            subs += pieces(s)
        for k, (a, b, t) in enumerate(subs):
            nxt = subs[k + 1][0] if k + 1 < len(subs) else b + 2
            end = min(max(b + 0.4, a + 1.3), nxt - 0.05)
            lines.append("%s|%d|%.2f|%.2f|%s" % (name, k, a, end, t))
    open(os.path.join(A, "draft.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(len(lines), "subtitles ->", os.path.join(A, "draft.txt"))


if __name__ == "__main__":
    main()
