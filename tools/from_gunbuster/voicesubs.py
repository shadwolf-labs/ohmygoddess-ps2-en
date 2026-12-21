r"""Subtitles for voice clips that play with no text on screen (NOTES.md "Voices", "Voice subtitles").

English in script/voices_en.txt: "FILE|Japanese heard|English" (FILE = our voice file number, game id - 1;
English "-" = no subtitle, "A || B" = parts sharing the clip's time by length). Drafted by
tools/voice_draft.py from Whisper.

How it shows: the main loop's call to the voice update (jal 0x20F1A0 at 0x1EADEC) goes to our vs_frame,
which calls it, then looks at the last voice the game loaded (0x29EEFC). When that id changes and has an
English line, the line is shown for the clip's length (+0.3 s, timed by the vblank counter 0x2CFA54) through the game's own text renderer
FUN_00114620(text, x, y, 0x1007, 0) - each row centred (width = measure(text) % 1000). Rows are stored
separately, so no newline codes. Our code and table go after the movie-subtitle block (moviesubs.apply).

  python -X utf8 tools/voicesubs.py check      -> wraps every line, reports long ones
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import fit  # noqa: E402
import mipsasm  # noqa: E402
from game import ROOT  # noqa: E402

SRC = os.path.join(ROOT, "script", "voices_en.txt")
LENGTHS = os.path.join(ROOT, "work", "audio", "voices", "list.json")
GRP_LENGTHS = os.path.join(ROOT, "work", "audio", "grp", "list.json")   # sounds stored in GRP (FILE < 1000)
HOOK = 0x1EADEC                # jal 0x20F1A0 (voice update) in the main loop
VOICE_UPDATE = 0x20F1A0
LAST_ID = 0x29EEFC             # last voice id loaded (FUN_0020F648)
RENDER = 0x114620
LAYER = 0x1007                 # drawn above the menus/button bar (0x1005) and message windows (0x1006)
ROW_PX = 560
ROW_Y = (372, 398)             # tops of the two rows (one row: the lower); inside the TV-safe area
BATTLE_UP = 60                 # GRP sounds (Buster Voice, battle only): rows this much higher (battle HUD below)
if os.environ.get("GB_VOICETEST") == "up":     # for tests: rows over the scene to see the shadow
    ROW_Y = (200, 226)
FPS = 60                       # timed in vblanks (60 a second)
VBLANKS = 0x2CFA54             # vblank counter (handler 0x1EEE88)
BAD = set('@#;<>%~$|`\\{}')

CODE = r"""
vs_frame:
    addiu sp, sp, -48
    sd ra, 0(sp)
    sd s0, 8(sp)
    sd s1, 16(sp)
    jal VOICE_UPDATE
    nop
    lui t0, %hi(LAST_ID)
    lw t0, %lo(LAST_ID)(t0)
    lui s0, %hi(VS_VARS)
    addiu s0, s0, %lo(VS_VARS)
    lw t1, 0(s0)                    # id we saw last frame
    beq t0, t1, vs_show
    nop
    sw t0, 0(s0)
    sw zero, 4(s0)                  # nothing to show
    lui t2, %hi(VS_TABLE)
    addiu t2, t2, %lo(VS_TABLE)
vs_find:
    lhu t3, 0(t2)
    beq t3, zero, vs_show
    nop
    beq t3, t0, vs_found
    nop
    beq zero, zero, vs_find
    addiu t2, t2, 8
vs_found:                           # entry: u16 id, u16 parts, u32 -> parts (u16 from, u16 to, u32 row, u32 row)
    lhu t4, 2(t2)
    sw t4, 4(s0)                    # parts
    lw t4, 4(t2)
    sw t4, 8(s0)                    # -> parts
    lui t5, %hi(VBLANKS)
    lw t5, %lo(VBLANKS)(t5)
    sw t5, 12(s0)                   # start
vs_show:
    lw t4, 4(s0)
    blez t4, vs_out
    nop
    lui t5, %hi(VBLANKS)
    lw t5, %lo(VBLANKS)(t5)
    lw t6, 12(s0)
    subu t5, t5, t6                 # vblanks since the clip started
    lw s1, 8(s0)
vs_part:
    lhu t6, 2(s1)                   # to
    sltu t7, t5, t6
    bne t7, zero, vs_this
    nop
    addiu t4, t4, -1
    bgtz t4, vs_part
    addiu s1, s1, 12
    beq zero, zero, vs_out          # past the last part: done
    sw zero, 4(s0)
vs_this:
    lhu t6, 0(s1)                   # from
    sltu t7, t5, t6
    bne t7, zero, vs_out            # a gap between parts
    nop
    lw a0, 4(s1)                    # first row
    beq a0, zero, vs_out
    nop
    lw t5, 8(s1)                    # second row (0: one row, drawn on the lower line)
    beq t5, zero, vs_one
    addiu a2, zero, ROW_Y1
    jal vs_row
    addiu a2, zero, ROW_Y0
    lw a0, 8(s1)
    addiu a2, zero, ROW_Y1
vs_one:
    jal vs_row
    nop
vs_out:
    ld s1, 16(sp)
    ld s0, 8(sp)
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 48

vs_row:                             # a0 = "#0008" + text, a2 = y: centred, black shadow 2 px down-right
    lui t6, %hi(VS_VARS)
    lw t6, %lo(VS_VARS)(t6)         # the clip's id
    sltiu t6, t6, 1000              # GRP sounds (ids < 1000) play only in battle:
    beq t6, zero, vs_row2           # rows BATTLE_UP px higher, above the move bar and gauges
    nop
    addiu a2, a2, BATTLE_DY
vs_row2:
    addiu sp, sp, -48
    sd ra, 0(sp)
    sd a0, 8(sp)
    sd a2, 16(sp)
    addiu a1, zero, 0
    addiu a2, zero, 0
    addiu a3, zero, 0
    jal RENDER                      # measure: lines * 1000 + width
    addiu t0, zero, 0
    addiu t1, zero, 1000
    div v0, t1
    mfhi t1
    srl t1, t1, 1
    addiu a1, zero, 322
    subu a1, a1, t1
    sd a1, 24(sp)
    ld a0, 8(sp)
    ld a2, 16(sp)
    addiu a2, a2, 2
    addiu a3, zero, LAYER
    jal RENDER                      # shadow (colour code #0008 = black)
    addiu t0, zero, 0
    ld a1, 24(sp)
    addiu a1, a1, -2
    ld a0, 8(sp)
    addiu a0, a0, 5                 # past the colour code: the game's white
    ld a2, 16(sp)
    addiu a3, zero, LAYER
    jal RENDER
    addiu t0, zero, 0
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 48
"""


def clean(text):
    bad = set(text) & BAD
    if bad:
        raise SystemExit("voicesubs: characters the game treats as codes in %r: %s" % (text, "".join(bad)))
    text.encode("ascii")
    return text


def rows(text):
    out = fit.wrap(clean(text), ROW_PX).split("\n")
    if len(out) > 2:
        raise SystemExit("voicesubs: more than 2 rows: %r" % text)
    return out


def parts(text, secs):
    """'A || B' = parts sharing the clip's time by length -> [(from, to, rows)] in vblanks."""
    ps = [clean(p.strip()) for p in text.split("||")]
    total = sum(len(p) for p in ps)
    out, t = [], 0.0
    for k, p in enumerate(ps):
        t1 = secs if k == len(ps) - 1 else t + secs * len(p) / total
        out.append((int(t * FPS), int(t1 * FPS), rows(p)))
        t = t1
    return out


def load():
    subs = {}
    if os.environ.get("GB_VOICETEST"):          # for tests: the first two voices of the opening scene
        subs[13001] = parts("TEST: voice subtitle, one row", 3)
        subs[13023] = parts("TEST: a longer voice subtitle that has to be wrapped onto a second row because "
                            "it is far too wide for one. || TEST: and a second part after it.", 6)
    if not os.path.exists(SRC):
        return subs
    lengths = json.load(open(LENGTHS))
    if os.path.exists(GRP_LENGTHS):      # GRP sounds (tools/grp_sounds.py): FILE = GRP file, game id = file + 1
        lengths.update(json.load(open(GRP_LENGTHS)))
    for line in open(SRC, encoding="utf-8").read().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        f, _jp, en = line.split("|", 2)
        en = en.strip()
        if en == "-" or not en:
            continue
        subs[int(f) + 1] = parts(en, lengths[f.strip()] + 0.3)      # game id = file + 1
    return subs


def block(base, subs):
    """Our code + table + parts + text at base -> (bytes, {label: address})."""
    ext = {"VOICE_UPDATE": VOICE_UPDATE, "LAST_ID": LAST_ID, "VBLANKS": VBLANKS, "RENDER": RENDER,
           "LAYER": LAYER, "ROW_Y0": ROW_Y[0], "ROW_Y1": ROW_Y[1], "BATTLE_DY": (-BATTLE_UP) & 0xFFFF}
    dummy = dict(ext, VS_VARS=0, VS_TABLE=0)
    n = len(mipsasm.assemble(CODE, base, dummy, ee=True)[0])
    vars_ = base + ((n + 15) & ~15)
    table = vars_ + 16
    partbase = table + 8 * (len(subs) + 1)
    nparts = sum(len(v) for v in subs.values())
    text = partbase + 12 * nparts
    tab, prt, blob = bytearray(), bytearray(), bytearray()
    for vid in sorted(subs):
        tab += struct.pack("<HHI", vid, len(subs[vid]), partbase + len(prt))
        for t0, t1, rs in subs[vid]:
            ptrs = []
            for r in rs:
                ptrs.append(text + len(blob))
                blob += b"#0008" + r.encode("ascii") + b"\0"
            ptrs += [0] * (2 - len(ptrs))
            prt += struct.pack("<HHII", min(t0, 0xFFFF), min(t1, 0xFFFF), *ptrs)
    tab += bytes(8)
    ext.update(VS_VARS=vars_, VS_TABLE=table)
    code, labels = mipsasm.assemble(CODE, base, ext, ee=True)
    out = bytearray(text + len(blob) - base)
    out[0:len(code)] = code
    out[table - base:table - base + len(tab)] = tab
    out[partbase - base:partbase - base + len(prt)] = prt
    out[text - base:] = blob
    return bytes(out), labels


def extra(base):
    """For moviesubs.apply: (bytes at base, {site: (old word, new word)})."""
    subs = load()
    if not subs:
        return b"", {}
    data, labels = block(base, subs)
    print("voice subtitles: %d clips, 0x%x bytes" % (len(subs), len(data)))
    return data, {HOOK: (0x0C000000 | VOICE_UPDATE >> 2, 0x0C000000 | labels["vs_frame"] >> 2)}


def check():
    subs = load()
    for vid, ps in sorted(subs.items()):
        for t0, t1, rs in ps:
            for r in rs:
                if fit.px_len(r) > ROW_PX:
                    print("long row", vid, r)
    print("%d voice subtitles" % len(subs))


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        check()
