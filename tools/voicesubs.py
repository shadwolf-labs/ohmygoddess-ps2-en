r"""Subtitles for voice clips that play with no text on screen (NOTES.md "Voice subtitles").

English in script/voices/*.json: {"CLIP": "English"} (CLIP = name in DBGM1/VCE1J.BIN; "-" = no subtitle; "\n" in
the English = row break, else wrapped to ROW_PX; at most 2 rows). Batches script/voices/v*.tsv (tools/voice_draft.py).

How it shows (all in our own program segment after the game's .bss, like Gunbuster's):
- Loading: the two voice-load wrappers tail-jump to the loader FUN_001D6B90(name, slot, wait) (0x12028C, 0x120308);
  they jump to our vs_load instead, which calls the loader and, if it succeeded, stores our table entry for that
  name (or 0) for the slot (0/1).
- Playing: FUN_001D7040 sets 0x2E1100 = 1 and the slot in 0x24BA38; the sound poll clears 0x2E1100 when the clip ends.
- Drawing: the main loop's profiler call "jal 0x1D0DB8; li a0,5" (0x1CFAE4, after the game update, before the draw
  layers are linked) goes to our vs_frame: while a clip plays whose slot has an entry, each row is drawn by the
  game's text renderer FUN_00121028(1.0f, text, x, y, size, size, layer, 0, 0), centred (measured first with
  x = y = -10000), on a black box (one solid BLOCK glyph of tools/font.py, "#8000" = black, stretched to the
  row's width) on the layer below - so it stays readable over the game's own hint windows.
- Memory: the block's end becomes the heap start (0x1001E4 lui/0x1001EC addiu), the end used for the free-memory
  sum (0x1D1200/0x1D1210) and the sbrk start word (0x228844).

  python -X utf8 tools/voicesubs.py check     -> wraps every line, reports problems
  OMG_VOICETEST=NAME,NAME (build): those clips get a test subtitle (and B10010BE a one-row one)
"""
import glob
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import fit  # noqa: E402
import font  # noqa: E402
import mipsasm  # noqa: E402
from game import ROOT  # noqa: E402

SRC = os.path.join(ROOT, "script", "voices")       # *.json {"CLIP": "English" or "-"}, "_..." keys ignored
ORG = 0x2ECB00                 # after the game's .bss (end 0x2ECAC4)
OLD_END = 0x2ECAC4
END_PAIRS = [(0x1001E4, 0x1001EC), (0x1D1200, 0x1D1210)]
END_WORD = 0x228844
LOADER = 0x1D6B90
LOAD_SITES = (0x12028C, 0x120308)          # j LOADER
PROF = 0x1D0DB8
FRAME_SITE = 0x1CFAE4                      # jal PROF (a0 = 5 in the delay slot)
PLAYING = 0x2E1100
VSLOT = 0x24BA38
RENDER = 0x121028
SIZE = 100
LAYER = 0x524                   # higher layer numbers are drawn in front (0x518 was under the event box); 0x524 = last
LAYER_SHADOW = 0x523            # the black box behind the row
BOX_PAD = 6                     # box: PAD px either side of the text; one BLOCK glyph (22 px cell) stretched:
BOX_Y, BOX_H = -2, 118          # width % = (w + 2 PAD) * 291 >> 6 (~100/22), 26 px tall from the row top - 2
ROW_PX = 560
ROW_Y = (372, 398)             # tops of the two rows (one row: the lower); inside the TV-safe area
if os.environ.get("OMG_VOICETEST_Y"):          # for tests: rows elsewhere
    ROW_Y = (int(os.environ["OMG_VOICETEST_Y"]), int(os.environ["OMG_VOICETEST_Y"]) + 26)
BAD = set("#<>;|^`~{}\\@$%_")

CODE = r"""
vs_load:
    addiu sp, sp, -48
    sd ra, 0(sp)
    sd s0, 8(sp)
    sd s1, 16(sp)
    move s0, a0
    jal LOADER
    move s1, a1
    sd v0, 24(sp)
    bne v0, zero, vl_out
    nop
    lui t0, %hi(VS_TABLE)
    addiu t0, t0, %lo(VS_TABLE)
vl_next:
    lbu t1, 0(t0)
    beq t1, zero, vl_none
    move t2, s0
    move t3, t0
vl_cmp:
    lbu t4, 0(t2)
    lbu t5, 0(t3)
    bne t4, t5, vl_skip
    nop
    beq t4, zero, vl_set
    addiu t2, t2, 1
    beq zero, zero, vl_cmp
    addiu t3, t3, 1
vl_skip:
    beq zero, zero, vl_next
    addiu t0, t0, 20
vl_none:
    move t0, zero
vl_set:
    andi t1, s1, 1
    sll t1, t1, 2
    lui t2, %hi(VS_CUR)
    addiu t2, t2, %lo(VS_CUR)
    addu t2, t2, t1
    sw t0, 0(t2)
vl_out:
    ld v0, 24(sp)
    ld s1, 16(sp)
    ld s0, 8(sp)
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 48

vs_frame:
    addiu sp, sp, -32
    sd ra, 0(sp)
    sd s0, 8(sp)
    jal PROF
    nop
    lui t0, %hi(PLAYING)
    lb t0, %lo(PLAYING)(t0)
    blez t0, vf_out
    nop
    lui t1, %hi(VSLOT)
    lw t1, %lo(VSLOT)(t1)
    andi t1, t1, 1
    sll t1, t1, 2
    lui t2, %hi(VS_CUR)
    addiu t2, t2, %lo(VS_CUR)
    addu t2, t2, t1
    lw s0, 0(t2)
    beq s0, zero, vf_out
    nop
    lw a0, 16(s0)
    beq a0, zero, vf_one
    nop
    lw a0, 12(s0)
    jal vs_row
    addiu a2, zero, ROW_Y0
    lw a0, 16(s0)
    jal vs_row
    addiu a2, zero, ROW_Y1
    beq zero, zero, vf_out
    nop
vf_one:
    lw a0, 12(s0)
    jal vs_row
    addiu a2, zero, ROW_Y1
vf_out:
    ld s0, 8(sp)
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 32

vs_row:
    addiu sp, sp, -48
    sd ra, 0(sp)
    sd a0, 8(sp)
    sd a2, 16(sp)
    sd s1, 24(sp)
    lui t9, %hi(VS_ONE)
    lwc1 f12, %lo(VS_ONE)(t9)
    addiu a0, a0, 5
    addiu a1, zero, -10000
    addiu a2, zero, -10000
    addiu a3, zero, SIZE
    addiu t0, zero, SIZE
    move t1, zero
    move t2, zero
    jal RENDER
    move t3, zero
    sra t1, v0, 1
    addiu s1, zero, 320
    subu s1, s1, t1
    addiu t2, v0, BOX_PAD2
    addiu t3, zero, 291
    mult t2, t2, t3
    sra t2, t2, 6
    sd t2, 32(sp)
    lui t9, %hi(VS_ONE)
    lwc1 f12, %lo(VS_ONE)(t9)
    lui a0, %hi(VS_BOX)
    addiu a0, a0, %lo(VS_BOX)
    addiu a1, s1, BOX_X
    ld a2, 16(sp)
    addiu a2, a2, BOX_Y
    ld a3, 32(sp)
    addiu t0, zero, BOX_H
    addiu t1, zero, LAYER_SHADOW
    move t2, zero
    jal RENDER
    move t3, zero
    lui t9, %hi(VS_ONE)
    lwc1 f12, %lo(VS_ONE)(t9)
    ld a0, 8(sp)
    addiu a0, a0, 5
    move a1, s1
    ld a2, 16(sp)
    addiu a3, zero, SIZE
    addiu t0, zero, SIZE
    addiu t1, zero, LAYER
    move t2, zero
    jal RENDER
    move t3, zero
    ld s1, 24(sp)
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 48
"""


def at(addr):
    return addr - 0x100000 + 0x1000


def clean(text):
    bad = set(text) & BAD
    if bad:
        raise SystemExit("voicesubs: characters the game treats as codes in %r: %s" % (text, "".join(bad)))
    text.encode("ascii")
    return text


def rows(text):
    text = clean(text.replace("\\n", "\n"))
    out = fit.wrap(text, ROW_PX).split("\n")
    if len(out) > 2:
        raise SystemExit("voicesubs: more than 2 rows: %r" % text)
    for r in out:
        if fit.px_len(r) > ROW_PX:
            raise SystemExit("voicesubs: row too long: %r" % r)
    return out


def load():
    subs = {}
    if os.environ.get("OMG_VOICETEST"):
        for n in os.environ["OMG_VOICETEST"].split(","):
            subs[n] = rows("TEST %s: a voice subtitle that is long enough that it wraps onto a second row." % n)
        subs["B10010BE"] = rows("TEST: one row (B10010BE).")
    for f in sorted(glob.glob(os.path.join(SRC, "*.json"))):
        for name, en in json.load(open(f, encoding="utf-8")).items():
            if name.startswith("_") or not en or en.strip() == "-":
                continue
            subs[name] = rows(en.strip())
    return subs


def block(subs, base=ORG):
    """-> (bytes at base, labels)."""
    ext = {"LOADER": LOADER, "PROF": PROF, "PLAYING": PLAYING, "VSLOT": VSLOT, "RENDER": RENDER, "SIZE": SIZE,
           "LAYER": LAYER, "LAYER_SHADOW": LAYER_SHADOW, "ROW_Y0": ROW_Y[0], "ROW_Y1": ROW_Y[1],
           "BOX_PAD2": 2 * BOX_PAD, "BOX_X": -BOX_PAD, "BOX_Y": BOX_Y, "BOX_H": BOX_H}
    dummy = dict(ext, VS_TABLE=0, VS_CUR=0, VS_ONE=0, VS_BOX=0)
    n = len(mipsasm.assemble(CODE, base, dummy, ee=True)[0])
    cur = base + ((n + 15) & ~15)                # u32 entry per slot, then 1.0f, then the box text
    one = cur + 8
    box = cur + 16
    table = cur + 24
    text = table + 20 * (len(subs) + 1)
    tab, blob = bytearray(), bytearray()
    for name in sorted(subs):
        nb = name.encode("ascii")
        assert len(nb) < 12, name
        ptrs = []
        for r in subs[name]:
            ptrs.append(text + len(blob))
            blob += b"#8000" + fit.encode(r) + b"\0"
        ptrs += [0] * (2 - len(ptrs))
        tab += nb.ljust(12, b"\0") + struct.pack("<II", *ptrs)
    tab += bytes(20)
    ext.update(VS_TABLE=table, VS_CUR=cur, VS_ONE=one, VS_BOX=box)
    code, labels = mipsasm.assemble(CODE, base, ext, ee=True)
    out = bytearray(text + len(blob) - base)
    out[0:len(code)] = code
    out[one - base:one - base + 4] = struct.pack("<f", 1.0)
    out[box - base:box - base + 7] = b"#8000" + bytes([font.BLOCK, 0])
    out[table - base:table - base + len(tab)] = tab
    out[text - base:] = blob
    end = (base + len(out) + 255) & ~255
    out += bytes(end - base - len(out))
    labels["end"] = end
    return bytes(out), labels


def extra(base):
    """For moviesubs.apply: (bytes at base, {site: (old word, new word)})."""
    subs = load()
    if not subs:
        return b"", {}
    data, labels = block(subs, base)
    print("voice subtitles: %d clips, 0x%x bytes" % (len(subs), len(data)))
    sites = {s: (0x08000000 | LOADER >> 2, 0x08000000 | labels["vs_load"] >> 2) for s in LOAD_SITES}
    sites[FRAME_SITE] = (0x0C000000 | PROF >> 2, 0x0C000000 | labels["vs_frame"] >> 2)
    return data, sites


def apply(elf):
    """Alone (no movie subtitles block): kept for tests; tools/build.py uses moviesubs.apply(elf, extra)."""
    subs = load()
    if not subs:
        return elf
    b = bytearray(elf)
    data, labels = block(subs)
    end = labels["end"]
    for site in LOAD_SITES:
        w = struct.unpack_from("<I", b, at(site))[0]
        assert w == 0x08000000 | LOADER >> 2, hex(site)
        struct.pack_into("<I", b, at(site), 0x08000000 | labels["vs_load"] >> 2)
    w = struct.unpack_from("<I", b, at(FRAME_SITE))[0]
    assert w == 0x0C000000 | PROF >> 2, hex(FRAME_SITE)
    struct.pack_into("<I", b, at(FRAME_SITE), 0x0C000000 | labels["vs_frame"] >> 2)
    hi, lo = (end + 0x8000) >> 16, end & 0xFFFF
    old_hi, old_lo = (OLD_END + 0x8000) >> 16, OLD_END & 0xFFFF
    for lui, addiu in END_PAIRS:
        w1, w2 = struct.unpack_from("<I", b, at(lui))[0], struct.unpack_from("<I", b, at(addiu))[0]
        assert w1 >> 26 == 0x0F and w1 & 0xFFFF == old_hi and w2 & 0xFFFF == old_lo, hex(lui)
        struct.pack_into("<I", b, at(lui), (w1 & 0xFFFF0000) | hi)
        struct.pack_into("<I", b, at(addiu), (w2 & 0xFFFF0000) | lo)
    assert struct.unpack_from("<I", b, at(END_WORD))[0] == OLD_END
    struct.pack_into("<I", b, at(END_WORD), end)
    phoff, = struct.unpack_from("<I", b, 0x1C)
    phnum, = struct.unpack_from("<H", b, 0x2C)
    assert phnum == 1 and b[phoff + 32:phoff + 64] == bytes(32)
    off = (len(b) + 15) & ~15
    b += bytes(off - len(b)) + data
    struct.pack_into("<8I", b, phoff + 32, 1, off, ORG, ORG, len(data), len(data), 7, 0x10)
    struct.pack_into("<H", b, 0x2C, 2)
    print("voice subtitles: %d clips, block 0x%x-0x%x" % (len(subs), ORG, end))
    return bytes(b)


def check():
    subs = load()
    print("%d voice subtitles" % len(subs))


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        check()
