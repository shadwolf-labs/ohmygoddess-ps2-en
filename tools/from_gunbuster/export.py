"""Export every text string to translate, once each, in game order, as batches for translators.

  python -X utf8 -I tools/export.py

Writes (not in git: game text)
  script/ids.json            {id: Japanese}  ids S00001... (scene lines, SCR files in order) and D00001...
                             (DAT strings, file by file)
  script/batches/NNN.tsv     id <TAB> context <TAB> Japanese ("\\n" shown as " / ")
                             ~5,000 Japanese characters per batch, never splitting a scene file
Existing ids keep their numbers (new strings get new ids at the end).
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ptrtext, scrtext  # noqa: E402

ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "script")
BATCH_CHARS = 5000


def scene_items():
    d = os.path.join(ROOT, "work", "unpacked", "SCR")
    for f in sorted(os.listdir(d)):
        u = open(os.path.join(d, f), "rb").read()
        for n, ln in enumerate(scrtext.records(u)):
            a, b, voice = struct.unpack_from("<hhI", u, ln.ptr - 12)
            yield "S", "SCR%s" % f[:4], "SCR%s#%d spk%d voice%d" % (f[:4], n, a, voice), ln.key


def dat_items():
    d = os.path.join(ROOT, "work", "unpacked", "DAT")
    for f in sorted(os.listdir(d)):
        u = open(os.path.join(d, f), "rb").read()
        if not ptrtext.has_layout(u):
            continue
        for t, (s, ptrs) in sorted(ptrtext.strings(u).items()):
            yield "D", "DAT%s" % f[:4], "DAT%s@%X" % (f[:4], t), s


def main():
    os.makedirs(os.path.join(SCRIPT, "batches"), exist_ok=True)
    p = os.path.join(SCRIPT, "ids.json")
    ids = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    by_jp = {v: k for k, v in ids.items()}
    count = {"S": sum(k[0] == "S" for k in ids), "D": sum(k[0] == "D" for k in ids)}
    groups = []          # (group name, [(id, ctx, jp)])
    seen = set()
    for kind, grp, ctx, jp in list(scene_items()) + list(dat_items()):
        if jp in seen:
            continue
        seen.add(jp)
        if jp not in by_jp:
            count[kind] += 1
            k = "%s%05d" % (kind, count[kind])
            ids[k] = jp; by_jp[jp] = k
        if not groups or groups[-1][0] != grp:
            groups.append((grp, []))
        groups[-1][1].append((by_jp[jp], ctx, jp))
    json.dump(ids, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    batches, cur, size = [], [], 0
    for grp, items in groups:
        chars = sum(len(j) for _, _, j in items)
        kind = items[0][0][0]
        if cur and (size + chars > BATCH_CHARS or cur[-1][0][0] != kind):
            batches.append(cur); cur, size = [], 0
        cur += items; size += chars
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        with open(os.path.join(SCRIPT, "batches", "%03d.tsv" % i), "w", encoding="utf-8") as f:
            f.write("id\tcontext\tjapanese\n")
            for k, ctx, jp in b:
                f.write("%s\t%s\t%s\n" % (k, ctx, jp.replace("\n", " / ").replace("\t", " ")))
    print("%d strings (%d scene, %d DAT), %d batches" % (len(seen), count["S"], count["D"], len(batches)))


if __name__ == "__main__":
    main()
