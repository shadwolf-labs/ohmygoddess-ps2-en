"""Build the test disc test_j.iso from the original disc + our English. Always starts from the original files.

  1. Text: EVT message files + DAT text files (pointer strings, tools/dattext.py), DAT fixed fields
     (PCHRS names, STR_MCSVS save descriptions), program strings (in place). English from script/en/*.json
     + script/fixed.json (tools/texttable.py), wrapped by tools/fit.py, '!' and "'" written as font aliases.
  2. Font: ZENFONTF with left-aligned English letters and the alias glyphs (tools/font.py).
  3. Program: proportional English letters (tools/elfpatch.py) + program strings + voice subtitles
     (tools/voicesubs.py, our own program segment).
  4. Archives re-packed (tools/pk.py, tools/archive.py); the file cache CACHE0/CACHE1 updated (tools/cache.py).
  5. tools/ps2/isopatch.py writes test_j.iso (the original is only read).

  python -X utf8 -I tools/build.py [--proof]      (--proof: also script/proof.json, test lines by id)
Switches (environment): OMG_SKIP=text,font,pics,elf,movies,voices leave a step out
(within text: evt, dat, elfstr = story lines, DAT texts, program strings).
"""
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import archive  # noqa: E402
import cache  # noqa: E402
import dattext  # noqa: E402
import elfpatch  # noqa: E402
import elftext  # noqa: E402
import fit  # noqa: E402
import font  # noqa: E402
import pics  # noqa: E402
import pk  # noqa: E402
import texttable  # noqa: E402
import moviesubs  # noqa: E402
import voicesubs  # noqa: E402
from export import DAT_PTR, PREFIX  # noqa: E402
from game import ORIGINAL, ROOT, TEST, local_path  # noqa: E402

SKIP = set(filter(None, os.environ.get("OMG_SKIP", "").split(",")))
WORK = os.path.join(ROOT, "work", "build")


def tables(proof):
    """{full Japanese string (with its prefix code): English laid out (with the prefix)} per kind, + fixed."""
    ids = texttable.ids()
    en = texttable.english("proof.json" if proof else None)
    by_kind = {"S": {}, "D": {}, "F": {}, "P": {}}
    for k, e in ids.items():
        v = en.get(k)
        if v is None:
            continue
        out = fit.layout(e["kind"], e["jp"], v, e["prefix"])
        by_kind[e["kind"]][e["prefix"] + e["jp"]] = e["prefix"].encode("cp932") + fit.encode(out)
        by_kind[e["kind"] + "jp"] = by_kind.get(e["kind"] + "jp", {})
        by_kind[e["kind"] + "jp"][e["jp"]] = v
    return by_kind


def lookup(t, kind, s):
    """English bytes for the Japanese s: exact, or the same text under another prefix code (texts are merged)."""
    if s in t[kind]:
        return t[kind][s]
    m = PREFIX.match(s)
    jp = s[m.end():] if m else s
    if jp in t.get(kind + "jp", {}):
        pre = m.group(1) if m else ""
        return pre.encode("cp932") + fit.encode(fit.layout(kind, jp, t[kind + "jp"][jp], pre))
    return None


def text_files(arc, names, t, kind):
    data = open(local_path(arc + ".BIN"), "rb").read()
    files, n, moved = {}, 0, 0
    for nm, off, sz in archive.entries(data):
        if nm not in names:
            continue
        raw = pk.decompress(data[off:off + sz])
        table = {}
        for s, _ in dattext.strings(raw).values():
            v = lookup(t, kind, s)
            if v is not None:
                table[s] = v
        new, rep, mov = dattext.apply(raw, table, lambda b: b)
        if rep:
            files[nm] = new
            n += rep
            moved += mov
    print("%s: %d strings in %d files (%d moved)" % (arc, n, len(files), moved))
    return files


def fixed_fields(files, table):
    """PCHRS 16-byte names, STR_MCSVS 52-byte save descriptions: written in place."""
    data = open(local_path("DAT.BIN"), "rb").read()
    n = 0
    for nm, size, step in (("PCHRS", 16, None), ("STR_MCSVS", 52, 0x34)):
        raw = bytearray(files.get(nm) or pk.decompress(archive.get(data, nm)))
        for m in list(re.finditer(rb'[^\x00]+', bytes(raw))):
            g = m.group()[:size]       # a full field runs straight into the next one (a model code): stop there
            try:
                s = g.decode("cp932")
            except UnicodeDecodeError:
                continue
            if s in table and raw[m.start() - 1] == 0:
                b = table[s]
                room = len(g)
                while room < size and m.start() + room < len(raw) and raw[m.start() + room] == 0:
                    room += 1          # the field's free zero bytes (stays inside the field)
                if len(b) >= room:
                    raise ValueError("%s: %r is %d bytes, the field has %d" % (nm, table[s], len(b), room))
                raw[m.start():m.start() + room] = b + bytes(room - len(b))
                n += 1
        files[nm] = bytes(raw)
    print("DAT fixed fields: %d" % n)


def elf_strings(elf, t):
    b = bytearray(elf)
    n = 0
    for a, (s, ptrs, room) in {**elftext.strings(elf), **elftext.extra_strings(elf)}.items():
        new = next((v for v in (lookup(t, k, s) for k in "PFD") if v is not None), None)
        if new is not None:
            if len(new) >= room:
                raise ValueError("program string at %x: %r is %d bytes, room %d" % (a, new, len(new), room))
            o = elftext.off(a)
            b[o:o + room] = new + bytes(room - len(new))
            n += 1
    print("program strings: %d" % n)
    return bytes(b)


def repack(arc, files):
    """files {name: unpacked bytes} -> new archive bytes."""
    data = open(local_path(arc + ".BIN"), "rb").read()
    packed = {nm: pk.compress(b) for nm, b in files.items()}
    out, moved = archive.replace(data, packed)
    if moved:
        print("%s laid out again: %d files moved" % (arc, len(moved)))
    return out


def main(argv):
    proof = "--proof" in argv
    os.makedirs(WORK, exist_ok=True)
    arcs_old = {a: open(local_path(a + ".BIN"), "rb").read() for a in ("EVT", "DAT", "GRP")}
    arcs_new = {}
    repl = []
    elf = open(local_path("SLPS_257.43"), "rb").read()
    if "text" not in SKIP:
        t = tables(proof)
        evt_names = [nm for nm, _, _ in archive.entries(arcs_old["EVT"]) if nm.endswith("M")]
        ev = text_files("EVT", evt_names, t, "S") if "evt" not in SKIP else None
        if ev:
            arcs_new["EVT"] = repack("EVT", ev)
        if "dat" not in SKIP:
            dt = text_files("DAT", DAT_PTR, t, "D")
            fixed_fields(dt, t["F"])
            arcs_new["DAT"] = repack("DAT", dt)
        if "elfstr" not in SKIP:
            elf = elf_strings(elf, t)
    if "font" not in SKIP:
        f0 = pk.decompress(archive.get(arcs_old["GRP"], "ZENFONTF"))
        f1, widths = font.build(f0)
        if widths != json.load(open(os.path.join(HERE, "widths.json"))):
            raise SystemExit("tools/widths.json is out of date: run tools/font.py")
        grp = {"ZENFONTF": f1}
        if "pics" not in SKIP:
            grp.update(pics.changed())
            print("pictures: %d" % (len(grp) - 1))
        arcs_new["GRP"] = repack("GRP", grp)
    if "elf" not in SKIP:
        elf = elfpatch.apply(elf, json.load(open(os.path.join(HERE, "widths.json"))))
    if "movies" not in SKIP or "voices" not in SKIP:     # our program segment: movie + voice subtitles
        elf = moviesubs.apply(elf, {} if "movies" in SKIP else None,
                              None if "voices" in SKIP else voicesubs.extra)
    if elf != open(local_path("SLPS_257.43"), "rb").read():
        p = os.path.join(WORK, "SLPS_257.43")
        open(p, "wb").write(elf)
        repl.append("SLPS_257.43=%s" % p)
    for a, b in arcs_new.items():
        if b != arcs_old[a]:
            p = os.path.join(WORK, a + ".BIN")
            open(p, "wb").write(b)
            repl.append("%s.BIN=%s" % (a, p))
    changed = {a: b for a, b in arcs_new.items() if b != arcs_old[a]}
    if changed:
        c0 = open(local_path("CACHE0.BLN"), "rb").read()
        c1 = open(local_path("CACHE1.BLN"), "rb").read()
        n0, n1, r = cache.rebuild(c0, c1, arcs_old, changed)
        print("cache: %d parts replaced, CACHE1 %d -> %d bytes" % (r, len(c1), len(n1)))
        for name, b, old in (("CACHE0.BLN", n0, c0), ("CACHE1.BLN", n1, c1)):
            if b != old:
                p = os.path.join(WORK, name)
                open(p, "wb").write(b)
                repl.append("%s=%s" % (name, p))
    args = [sys.executable, "-X", "utf8", "-I", os.path.join(HERE, "ps2", "isopatch.py"), ORIGINAL, TEST] + repl
    subprocess.run(args, check=True)
    print("test disc:", TEST)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
