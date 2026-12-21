"""Export every Japanese text of the game: script/ids.json + script/batches/NNN.tsv (for translators).

Kinds (id prefix):
  S  scene dialogue: EVT message files (*M), pointer-reached strings (tools/dattext.py). The code prefix
     ("|24'w04") is taken off and put back by the build; translators see only the line.
  D  data text reached through offset tables: DAT DATCNSTS (tutorials), MCARDS, STR_HLPS, STR_NOTES, STR_SYSS.
  F  fixed fields in DAT records: PCHRS object names (16 bytes), STR_MCSVS save descriptions (52 bytes).
  P  program data (SLPS_257.43, tools/elftext.py): encyclopedia, memories, action/condition words, names.
     Kept in place: English must fit the field (max bytes given).
One Japanese text = one id (the first place it appears); every place gets the same English.

ids.json: {id: {"jp": text, "kind": K, "where": [...], "ctx": "...", "max": bytes or 0, "prefix": code}}
  python -X utf8 -I tools/export.py
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dattext  # noqa: E402
import elftext  # noqa: E402
from game import ROOT, local_path  # noqa: E402

PREFIX = re.compile(r"^(\|[0-9][0-9](?:'w[0-9]+|\^[0-9])?)")
DAT_PTR = ["DATCNSTS", "MCARDS", "STR_HLPS", "STR_NOTES", "STR_SYSS"]
BATCH_CHARS = 4000
# program strings left alone: debug / test labels (never shown)
ELF_SKIP = set(range(0x238900, 0x2389E0)) | {0x24ACC8, 0x2279DA, 0x228AF9}
JPCH = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff]')


def unpacked(arc, name):
    return open(os.path.join(ROOT, "work", "unpacked", arc, name), "rb").read()


def label_of(data, t):
    """For an EVT message: the record's message id (pointer word before the text pointer)."""
    return None


def evt_lines():
    order = sorted(f for f in os.listdir(os.path.join(ROOT, "work", "unpacked", "EVT")) if f.endswith("M"))
    for f in order:
        b = unpacked("EVT", f)
        found = dattext.strings(b)
        # message records: 3 pointers (id, voice, text) in the table at 0x14
        n = struct.unpack_from("<I", b, 0x10)[0]
        recs = {}
        for i in range(0, n - 2, 3):
            l, v, t = struct.unpack_from("<3I", b, 0x14 + 4 * i)
            if t in found:
                g = lambda o: b[o:b.index(b"\0", o)].decode("latin-1")
                recs[t] = (g(l), g(v))
        for t in sorted(found, key=lambda x: (list(recs).index(x) if x in recs else 10 ** 6 + x)):
            # speaker: the record's message id and voice name are the two pointers before the text pointer
            p = found[t][1][0]
            try:
                l, v = struct.unpack_from("<2I", b, p - 8)
                lab = b[l:b.index(b"\0", l)].decode("ascii")
                voice = b[v:b.index(b"\0", v)].decode("ascii")
            except (ValueError, UnicodeDecodeError, struct.error):
                lab, voice = "?", "?"
            yield f, t, found[t][0], "%s %s voice %s" % (f, lab, voice)


def fixed_fields():
    b = unpacked("DAT", "PCHRS")
    for m in re.finditer(rb'[^\x00]+', b):
        try:
            # a name can fill its whole 16-byte field with no zero: the next field (a model code such as
            # OB0324O, the key the game searches by) follows at once - never part of the name
            s = m.group()[:16].decode("cp932")
        except UnicodeDecodeError:
            continue
        if b[m.start() - 1] == 0 and len(JPCH.findall(s)) >= 2 and not any(ord(c) < 0x20 or '\ue000' <= c <= '\uf8ff' for c in s):
            yield "PCHRS", m.start(), s, 15
    b = unpacked("DAT", "STR_MCSVS")
    for i in range(0x18, len(b) - 0x33, 0x34):
        e = b.find(b"\0", i, i + 0x34)
        if e > i:
            yield "STR_MCSVS", i, b[i:e].decode("cp932"), 51


def main():
    ids = {}
    by_jp = {}
    counters = {"S": 0, "D": 0, "F": 0, "P": 0}

    def add(kind, jp, where, ctx, mx=0, prefix=""):
        key = (kind if kind != "S" else "S", jp)
        k = by_jp.get(jp)
        if k is None:
            counters[kind] += 1
            k = "%s%05d" % (kind, counters[kind])
            by_jp[jp] = k
            ids[k] = {"jp": jp, "kind": kind, "where": [], "ctx": ctx, "max": mx, "prefix": prefix}
        ids[k]["where"].append(where)
        if mx and (not ids[k]["max"] or mx < ids[k]["max"]):
            ids[k]["max"] = mx
        return k

    for f, t, s, ctx in evt_lines():
        m = PREFIX.match(s)
        pre = m.group(1) if m else ""
        add("S", s[len(pre):], "EVT/%s@%X" % (f, t), ctx, 0, pre)
    for f in DAT_PTR:
        b = unpacked("DAT", f)
        for t, (s, ptrs) in sorted(dattext.strings(b).items()):
            m = PREFIX.match(s)
            pre = m.group(1) if m else ""
            add("D", s[len(pre):], "DAT/%s@%X" % (f, t), "DAT%s@%X" % (f, t), 0, pre)
    for f, o, s, mx in fixed_fields():
        add("F", s, "DAT/%s@%X" % (f, o), "DAT%s@%X" % (f, o), mx)
    elf = open(local_path("SLPS_257.43"), "rb").read()
    for a, (s, ptrs, room) in sorted(elftext.strings(elf).items()):
        if a in ELF_SKIP or not (len(JPCH.findall(s)) >= 2 or re.search(r'[\u3040-\u30ff]', s)):
            continue
        m = PREFIX.match(s)
        pre = m.group(1) if m else ""
        add("P", s[len(pre):], "ELF@%X" % a, "ELF@%X%s" % (a, " ptr" if ptrs else ""), room - 1 - len(pre))
    for a, (s, ptrs, room) in elftext.extra_strings(elf).items():     # found later: numbered last, in EXTRA order
        add("P", s, "ELF@%X" % a, "ELF@%X%s" % (a, " ptr" if ptrs else ""), room - 1)
    os.makedirs(os.path.join(ROOT, "script", "batches"), exist_ok=True)
    json.dump(ids, open(os.path.join(ROOT, "script", "ids.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # batches: scene lines in order, then the rest
    batch, size, n = [], 0, 0

    def flush():
        nonlocal batch, size, n
        if batch:
            n += 1
            with open(os.path.join(ROOT, "script", "batches", "%03d.tsv" % n), "w", encoding="utf-8") as fo:
                fo.write("id\tcontext\tmax\tjapanese\n")
                for k in batch:
                    e = ids[k]
                    fo.write("%s\t%s\t%s\t%s\n" % (k, e["ctx"], e["max"] or "", e["jp"].replace("\n", " / ").replace("\t", "\\t")))
        batch, size = [], 0

    last_kind = None
    for k, e in ids.items():
        if last_kind and e["kind"] != last_kind and e["kind"] in "DP" and last_kind not in "DFP":
            flush()
        last_kind = e["kind"]
        batch.append(k)
        size += len(JPCH.findall(e["jp"])) + len(re.findall(r'[^\x00-\x7f]', e["jp"])) // 2
        if size >= BATCH_CHARS:
            flush()
    flush()
    tot = sum(len(re.findall(r'[^\x00-\x7f]', e["jp"])) for e in ids.values())
    print("ids:", {k: v for k, v in counters.items()}, "Japanese chars:", tot, "batches:", n)


if __name__ == "__main__":
    main()
