"""Build the test disc test_j.iso from the original + the English in script/.

  python -X utf8 -I tools/build.py [--no-disc]

1. English from script/en/*.json (ids in script/ids.json, made by tools/export.py; wrapped by tools/fit.py)
   + script/scenes.json (hand overrides keyed by Japanese): scene lines into every SCR file
   (tools/scrtext.py), DAT strings into the DAT files (tools/ptrtext.py) -> SCR.BIN, DAT.BIN rebuilt.
2. Scene bundles (MCB1, a read cache - NOTES.md): every part from a changed archive is relabelled to the
   file's new place/size with the new bytes (bundles grow; a bundle past the 2 MB buffer drops the part).
3. The disc: tools/ps2/isopatch.py writes the changed archives (+ MCB0/MCB1 rewritten whole when bundles
   changed size, else the changed bundles are written in place).
Needs work/disc (tools/ps2/disc_extract.py) and work/unpacked (tools/unpack.py).
"""
import hashlib
import json
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import archive, elfpatch, fit, font, lz, mcb, moviesubs, pics, ps2disc, ptrtext, results, scrtext, signs, voicesubs  # noqa: E402
from game import ORIGINAL, ROOT, TEST  # noqa: E402
import re  # noqa: E402


def choices(text):
    """The renderer reads 08 z{a,b} items two bytes at a time (FUN_00114620, NOTES.md): give each
    English item an even length, or "Yes,No" would be read as "Ye" "s," and swallow the comma."""
    def even(m):
        items = [i + " " * (len(i.encode("cp932")) % 2) for i in m.group(1).split(",")]
        return "\x08z{" + ",".join(items) + "}"
    return re.sub(r"\x08z\{([^}]*)\}", even, text)

WORK = os.path.join(ROOT, "work")
BUILD = os.path.join(WORK, "build")
ARC_OF_TYPE = {0x17: "SCR", 0x18: "EVN", 0x19: "EVN2", 0x1B: "PRV", 0x00: "GRP", 0x01: "MAP", 0x02: "CHR",
               0x03: "OBJ", 0x04: "EFC"}


def load_json(name):
    p = os.path.join(ROOT, "script", name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def tables():
    """{Japanese: wrapped English} for scene lines (S ids) and DAT strings (D ids), from script/en/*.json
    (+ script/scenes.json, hand overrides keyed by Japanese)."""
    ids = load_json("ids.json")
    scene, dat = {}, {}
    d = os.path.join(ROOT, "script", "en")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        for k, en in json.load(open(os.path.join(d, f), encoding="utf-8")).items():
            if k.startswith("_") or not en or k not in ids:
                continue
            rng = os.environ.get("GB_DIDS")             # for tests: "342-360" = only these D ids
            if rng and k[0] == "D" and not int(rng.split("-")[0]) <= int(k[1:]) <= int(rng.split("-")[1]):
                continue
            jp = ids[k]
            tail = jp[len(jp.rstrip("\x08\x0c\t\x05\x07")):]     # end markers the English must keep
            if tail and not en.endswith(tail):
                en = en.rstrip("\x08\x0c\t\x05\x07") + tail
            scene[jp] = dat[jp] = choices(fit.wrap(en))   # one Japanese text = one English everywhere
    scene.update({k: fit.wrap(v) for k, v in load_json("scenes.json").items() if v})
    fixed = load_json("fixed.json")      # laid out by hand (tables): used as they are, both kinds
    scene.update(fixed); dat.update(fixed)
    dat.update(load_json("dat_fixed.json"))    # data-only English where a data label equals a dialogue line
    return scene, dat


def dat(table):
    d = os.path.join(WORK, "unpacked", "DAT")
    changed = {}
    total = moved = 0
    for f in sorted(os.listdir(d)):
        u = open(os.path.join(d, f), "rb").read()
        if not f.endswith(".bin") or not ptrtext.has_layout(u):
            continue
        only = os.environ.get("GB_DAT")                  # for tests: "14-37" = only these DAT files
        if only and not int(only.split("-")[0]) <= int(f[:4]) <= int(only.split("-")[1]):
            continue
        new, r, m = ptrtext.apply(u, table, move=not os.environ.get("GB_NOMOVE"))
        if r:
            changed[int(f[:4])] = (u, new)
            total += r; moved += m
    print("DAT strings: %d replaced in %d files (%d moved to a pool)" % (total, len(changed), moved))
    return changed


def scenes(table):
    d = os.path.join(WORK, "unpacked", "SCR")
    changed = {}
    moved = total = 0
    for f in sorted(os.listdir(d)):
        u = open(os.path.join(d, f), "rb").read()
        new, r, m = scrtext.apply(u, table)
        if r:
            changed[int(f[:4])] = (u, new)
            total += r; moved += m
    print("scene lines: %d replaced in %d files (%d moved to a pool)" % (total, len(changed), moved))
    return changed


TYPE_OF_ARC = {"GRP": 0, "MAP": 1, "CHR": 2, "OBJ": 3, "EFC": 4, "SCR": 0x17, "EVN": 0x18, "EVN2": 0x19,
               "DAT": 0x1A, "PRV": 0x1B}     # the program's archive list (0x2489b0): part type = list index
BUF = 0x200000                               # the game's bundle buffer (FUN_001104b8): a bundle can't be bigger


def up(n):
    return n + (-n % 0x800)


def bundles(changed, files):
    """The scene bundles are a read cache (NOTES.md): a part (type = archive, info = byte offset, slot =
    read size) is used only when a read asks for exactly that. For every archive that changed, every part
    from it is relabelled to the file's new place and size and given the new bytes; a bundle that would
    outgrow the buffer drops the part (the game then reads it from the disc).
    Returns (changed bundles {offset: bytes}, None) when no bundle changed size, else (all bundles in order,
    new MCB0)."""
    remap = {}
    for arc in changed:
        if arc + ".BIN" not in files:
            continue
        old = open(os.path.join(WORK, "disc", arc + ".BIN"), "rb").read()
        new = open(files[arc + ".BIN"], "rb").read()
        oe, ne = lz.archive_entries(old), lz.archive_entries(new)
        m = {}
        for i, ((oo, oz), (no, nz)) in enumerate(zip(oe, ne)):
            m[(oo, up(oz))] = (no, up(nz), new)
        remap[TYPE_OF_ARC[arc]] = m
    mcb0 = bytearray(open(os.path.join(WORK, "disc", "MCB0.BLN"), "rb").read())
    ents = mcb.index(bytes(mcb0))
    out, changed_blocks, resized, dropped, relabelled = [], {}, 0, 0, 0
    with ps2disc.DiscImage(ORIGINAL) as d:
        e = [x for x in d.walk() if x.path == "/MCB1.BLN"][0]
        head = d.read(e, 0, ents[0][0])
        for o, z, k in ents:
            b = d.read(e, o, z)
            ps = mcb.parts(b)
            if not any(t in remap for t, info, off, slot in ps):
                out.append(b); continue
            end = ps[-1][2] + ps[-1][3] if ps else 0
            chain = []
            for t, info, off, slot in ps:
                data = b[off:off + slot]
                if t in remap:
                    key = (info, slot)
                    if key not in remap[t]:
                        raise SystemExit("bundle %x: part type %x at %x matches no archive file" % (k, t, info))
                    no, nz, arcdata = remap[t][key]
                    data = arcdata[no:no + nz]
                    data += bytes(nz - len(data))
                    relabelled += (no, nz) != (info, slot)
                    info = no
                chain.append([t, info, data])
            body = lambda ch: b"".join(struct.pack("<3I", t, i, len(dd)) + dd for t, i, dd in ch)
            nb = body(chain) + b[end:]
            while up(len(nb)) > BUF:       # too big: drop the biggest relabelled part
                cand = [c for c in chain if c[0] in remap]
                c = max(cand, key=lambda c: len(c[2]))
                chain.remove(c); dropped += 1
                nb = body(chain) + b[end:]
            nb += bytes(-len(nb) % 0x800)
            if len(nb) != len(b):
                resized += 1
            if nb != b:
                changed_blocks[o] = nb
            out.append(nb)
    print("bundles: %d changed, %d resized, %d parts relabelled, %d dropped (read from disc instead)"
          % (len(changed_blocks), resized, relabelled, dropped))
    if not resized:
        return changed_blocks, None
    pos = 0
    for n, ((o, z, k), b) in enumerate(zip(ents, out)):
        if n == 0:
            pos = o
        struct.pack_into("<3I", mcb0, 0x10 + 12 * n, pos, len(b), k)
        pos += len(b)
    out.insert(0, head)                    # MCB1 starts with an empty area; keep it
    return out, bytes(mcb0)


def main(argv):
    os.makedirs(BUILD, exist_ok=True)
    scene_tab, dat_tab = tables()
    skip = os.environ.get("GB_SKIP", "").split(",")      # for tests: leave out dat / font / elf
    changed = {"SCR": scenes(scene_tab), "DAT": {} if "dat" in skip else dat(dat_tab)}
    old_font = open(os.path.join(WORK, "unpacked", "GRP", "0000.bin"), "rb").read()
    new_font, widths = font.build(old_font)
    if "dat" not in skip:          # the boot cache (tools/elfpatch.py) must hold DAT 7 + 11
        dsz = lambda b: len(lz.compress(b)) + (-len(lz.compress(b)) % 0x800)
        u7 = changed["DAT"].get(7, (None, open(os.path.join(WORK, "unpacked", "DAT", "0007.bin"), "rb").read()))[1]
        u11 = changed["DAT"].get(11, (None, open(os.path.join(WORK, "unpacked", "DAT", "0011.bin"), "rb").read()))[1]
        need = dsz(u7) + dsz(u11)
        print("boot cache: DAT 7 + 11 need 0x%x of 0x%x" % (need, elfpatch.CACHE_SIZE))
        if need > elfpatch.CACHE_SIZE or "elf" in skip and need > 0x4000:
            raise SystemExit("DAT 7 + 11 too big for the boot cache")
    changed["GRP"] = {}
    if "font" not in skip:
        changed["GRP"][0] = (old_font, new_font)
    if "pics" not in skip:
        changed["GRP"].update(pics.changed())          # English pictures (script/pictures.json)
        changed["GRP"].update(results.changed())       # result-screen labels (tools/results.py)
        for arc, ch in signs.changed().items():          # signs in the 3D world (script/signs.json)
            changed.setdefault(arc, {}).update(ch)
    elf = elfpatch.patch(open(os.path.join(WORK, "disc", "SLPS_254.47"), "rb").read(), widths)
    if "pics" not in skip:
        elf = results.patch_elf(elf)                     # ... and their label lists in the program
    if "movies" not in skip:
        elf = moviesubs.apply(elf, extra=None if "voices" in skip else voicesubs.extra)
        # movie subtitles (script/movies.json) + voice subtitles (script/voices_en.txt)
    open(os.path.join(BUILD, "SLPS_254.47"), "wb").write(elf)
    files = {}
    for arc, ch in changed.items():
        if not ch and os.environ.get("GB_PAD") != arc and not os.environ.get("GB_SHIFT", "").startswith(arc + ":"):
            continue
        data = open(os.path.join(WORK, "disc", arc + ".BIN"), "rb").read()
        new = archive.replace(data, {i: n for i, (o, n) in ch.items()})
        if os.environ.get("GB_PAD") == arc:              # for tests: grow the archive without changing it
            new += bytes(2048)
        if os.environ.get("GB_SHIFT", "").startswith(arc + ":"):   # for tests: move files from N up a sector
            k = int(os.environ["GB_SHIFT"].split(":")[1])
            ents = lz.archive_entries(new)
            n_, sec_, unit_, shift_, mask_ = struct.unpack_from("<5I", new, 0)
            o = ents[k][0]
            new = bytearray(new[:o] + bytes(sec_) + new[o:])
            for j in range(k, n_):
                w = struct.unpack_from("<I", new, 0x14 + 4 * j)[0]
                struct.pack_into("<I", new, 0x14 + 4 * j, w + (1 << shift_))
            new = bytes(new)
        p = os.path.join(BUILD, arc + ".BIN")
        open(p, "wb").write(new)
        files[arc + ".BIN"] = p
        print(arc + ".BIN", len(data), "->", len(new))
    if "elf" not in skip:
        files["SLPS_254.47"] = os.path.join(BUILD, "SLPS_254.47")
    blocks, new_mcb0 = bundles(changed, files)
    if "--no-disc" in argv:
        return 0
    if new_mcb0 is not None:            # bundles moved: whole MCB1/MCB0 rewritten by isopatch
        p0 = os.path.join(BUILD, "MCB0.BLN"); p1 = os.path.join(BUILD, "MCB1.BLN")
        open(p0, "wb").write(new_mcb0)
        with open(p1, "wb") as f:
            for b in blocks:
                f.write(b)
        files["MCB0.BLN"] = p0; files["MCB1.BLN"] = p1
    args = [sys.executable, "-X", "utf8", "-I", os.path.join(HERE, "ps2", "isopatch.py"), ORIGINAL, TEST]
    args += ["%s=%s" % (k, v) for k, v in files.items()]
    subprocess.run(args, check=True)
    if new_mcb0 is None:                # same layout: write the changed bundles in place
        with ps2disc.DiscImage(TEST) as d:
            lba = [x for x in d.walk() if x.path == "/MCB1.BLN"][0].lba
        with open(TEST, "r+b") as f:
            for o, b in blocks.items():
                f.seek(lba * 2048 + o); f.write(b)
    else:
        os.remove(os.path.join(BUILD, "MCB1.BLN"))
    print("test disc:", TEST)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
