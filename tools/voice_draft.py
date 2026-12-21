r"""Draft list of the text-less voice clips (tools/voice_extract.py) from Whisper.

For each clip: length, what each model heard (work/asr/voices/MODEL/NAME.json), and the closest line that has text
(script/ids.json, by shared 2-letter pieces): a clip whose words match such a line is probably an alternate take.

  python -X utf8 -I tools/voice_draft.py [MODEL ...]   -> work/asr/voices/draft.tsv
     columns: name, secs, agree (1 = all models heard the same words), heard (first model) / others, match id, score
"""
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
    s = re.sub(r"'w\d+|\|\d\d|#[0-9A-Fa-f]{4}", "", s)
    return PUNCT.sub("", s)


def grams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} or {s}


def heard(model, name):
    p = os.path.join(ASR, model, name + ".json")
    if not os.path.exists(p):
        return None
    return "".join(s["text"] for s in json.load(open(p, encoding="utf-8"))["segments"]).strip()


def main(argv):
    models = argv or ["large-v3", "large-v2"]
    lengths = json.load(open(os.path.join(ROOT, "work", "audio", "voices", "list.json")))
    ids = json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
    lines = [(i, grams(norm(e["jp"]))) for i, e in ids.items() if len(norm(e["jp"])) >= 2]
    out = ["name\tsecs\tagree\theard\tmatch\tscore"]
    for name in sorted(lengths):
        if name.startswith("AN"):
            continue
        hs = [heard(m, name) for m in models]
        hs = [h for h in hs if h is not None]
        if not hs:
            continue
        agree = int(len({norm(h) for h in hs}) == 1)
        g = grams(norm(hs[0]))
        best, score = "", 0.0
        for i, lg in lines:
            s = len(g & lg) / max(len(g), 1)
            if s > score:
                best, score = i, s
        out.append("%s\t%.2f\t%d\t%s\t%s\t%.2f" % (name, lengths[name], agree, " / ".join(hs), best, score))
    p = os.path.join(ASR, "draft.tsv")
    open(p, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(len(out) - 1, "clips ->", p)


if __name__ == "__main__":
    main(sys.argv[1:])
