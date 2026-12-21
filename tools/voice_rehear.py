r"""Table of the unsure voice clips (work/asr/voices/unsure.json): what every speech model heard, the helper's
doubt note, and our current English (script/voices/v*.json).

  python -X utf8 -I tools/voice_rehear.py [MODEL ...]   -> work/asr/voices/rehear.tsv
  models default: large-v3 large-v2 anime kotoba medium large-v3-turbo (missing ones are skipped)
  reads work/asr/voices/MODEL/NAME.json (segments) or NAME.srt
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
MODELS = ["large-v3", "large-v2", "anime", "kotoba", "medium", "large-v3-turbo"]


def heard(model, name):
    p = os.path.join(ASR, model, name + ".json")
    if os.path.exists(p):
        return "".join(s["text"] for s in json.load(open(p, encoding="utf-8"))["segments"]).strip()
    p = os.path.join(ASR, model, name + ".srt")
    if os.path.exists(p):
        rows = open(p, encoding="utf-8").read().split("\n")
        return "".join(r for r in rows if r and not r.strip().isdigit() and "-->" not in r).strip()
    return None


def main():
    models = [m for m in (sys.argv[1:] or MODELS) if os.path.isdir(os.path.join(ASR, m))]
    unsure = json.load(open(os.path.join(ASR, "unsure.json")))
    en, doubt = {}, {}
    for f in sorted(glob.glob(os.path.join(ROOT, "script", "voices", "v*.json"))):
        j = json.load(open(f, encoding="utf-8"))
        d = j.get("_doubt") or {}
        doubt.update(d if isinstance(d, dict) else {k: "" for k in d})
        en.update({k: v for k, v in j.items() if not k.startswith("_")})
    out = os.path.join(ASR, "rehear.tsv")
    with open(out, "w", encoding="utf-8") as fo:
        fo.write("clip\t" + "\t".join(models) + "\tenglish\tdoubt\n")
        for n in unsure:
            hs = [heard(m, n) or "" for m in models]
            fo.write("\t".join([n] + [re.sub(r"\s+", " ", h) for h in hs] + [en.get(n, ""), doubt.get(n, "")]) + "\n")
    print(len(unsure), "clips,", "models:", " ".join(models), "->", out)


if __name__ == "__main__":
    main()
