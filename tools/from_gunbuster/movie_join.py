r"""script/movies_en.txt (English) + work/asr/movies/draft.txt (times, Japanese) + script/movies_extra.json
(hand-placed items: captions, credits) -> script/movies.json for tools/moviesubs.py. Checks that every line
fits (2 lines of WRAP pixels) and stretches short subtitles toward a reading speed of CPS letters a second
(never past the next subtitle).

  python -X utf8 tools/movie_join.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moviesubs  # noqa: E402
from game import ROOT  # noqa: E402

DRAFT = os.path.join(ROOT, "work", "asr", "movies", "draft.txt")
EN = os.path.join(ROOT, "script", "movies_en.txt")
EXTRA = os.path.join(ROOT, "script", "movies_extra.json")
CPS = 17
GAP = 0.08


def main():
    draft = {}
    for line in open(DRAFT, encoding="utf-8"):
        if line.strip():
            name, n, a, b, jp = line.rstrip("\n").split("|", 4)
            draft[(name, int(n))] = (float(a), float(b), jp)
    out = {}
    seen = set()
    for line in open(EN, encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        name, n, en = line.rstrip("\n").split("|", 2)
        key = (name, int(n))
        if key not in draft:
            raise SystemExit("movie_join: %s|%s not in the draft" % key)
        seen.add(key)
        a, b, jp = draft[key]
        en = en.strip()
        items = out.setdefault(name, [])
        if en == "-":
            continue
        if en == "^":
            items[-1][1] = b
            items[-1][3]["jp"] += jp
            continue
        opt = {}
        if en.startswith("@top "):                  # above a message window filmed into the movie
            opt, en = {"top": True}, en[5:].strip()
        parts = [p.strip() for p in en.split("||")]
        total = sum(len(p) for p in parts)
        t = a
        for k, p in enumerate(parts):
            t1 = b if k == len(parts) - 1 else t + (b - a) * len(p) / total
            items.append([round(t, 2), round(t1, 2), p, dict(opt, jp=jp if k == 0 else "")])
            t = t1
    missing = sorted(set(draft) - seen)
    if missing:
        print("movie_join: %d draft lines without English, e.g. %s" % (len(missing), missing[:5]))
    if os.path.exists(EXTRA):
        for name, items in json.load(open(EXTRA, encoding="utf-8")).items():
            if not name.startswith("_"):
                out.setdefault(name, []).extend(items)
    _, table = moviesubs.build_font()
    stretched = 0
    for name, items in out.items():
        items.sort(key=lambda it: it[0])
        for k, it in enumerate(items):
            moviesubs.wrap(it[2], table)                      # raises if it does not fit
            nxt = items[k + 1][0] if k + 1 < len(items) else it[1] + 3
            want = it[0] + max(1.0, len(it[2]) / CPS)
            if it[1] < want:
                new = round(min(want, max(it[1], nxt - GAP)), 2)
                if new > it[1]:
                    stretched += 1
                    it[1] = new
    out = {k: v for k, v in out.items() if v}
    data = {"_note": "made by tools/movie_join.py from script/movies_en.txt: edit that, not this"}
    data.update(dict(sorted(out.items())))
    with open(moviesubs.SUBS, "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(" %s: [\n  %s\n ]" % (json.dumps(k), ",\n  ".join(
            json.dumps(it, ensure_ascii=False) for it in v)) if isinstance(v, list) else
            " %s: %s" % (json.dumps(k), json.dumps(v)) for k, v in data.items()) + "\n}\n")
    n = sum(len(v) for v in out.values())
    print("movies.json: %d subtitles in %d movies (%d lengthened for reading)" % (n, len(out), stretched))


if __name__ == "__main__":
    main()
