"""The English: script/en/*.json (from the translators) -> {id: English}; script/fixed.json overrides.

  english() -> {id: English or None}
"""
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def english(extra=None):
    en = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "script", "en", "*.json"))):
        for k, v in json.load(open(p, encoding="utf-8")).items():
            if not k.startswith("_"):
                en[k] = v
    for name in ["fixed.json"] + ([extra] if extra else []):
        p = os.path.join(ROOT, "script", name)
        if os.path.exists(p):
            for k, v in json.load(open(p, encoding="utf-8")).items():
                if not k.startswith("_"):
                    en[k] = v
    return en


def ids():
    return json.load(open(os.path.join(ROOT, "script", "ids.json"), encoding="utf-8"))
