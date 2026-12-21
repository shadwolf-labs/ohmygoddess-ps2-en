"""Program patches (SLPS_254.47) - translation only.

1. Proportional English letters: the text routine FUN_00114620 advances 12 px for every half-width letter,
   both when drawing (0x115160; spaces 0x115128) and when measuring (0x115204). Both now read the letter's width from a
   256-byte table (tools/widths.json, made by tools/font.py together with the left-aligned font). The table
   and two 5-instruction routines live in FUN_0021acb8 (904 bytes, a library routine nothing refers to: no
   call, jump, pointer or address half anywhere in the program). Measuring copies the drawing's rule of one
   extra pixel after each letter when text is shown smaller than 100% (tutorial boxes), so boxes fit the text.
3. The boot file cache (FUN_0020aed8, buffer from FUN_00100388) holds DAT files 7 and 11 (game numbers 7008,
   7012) and is exactly full in the original (0x3800 + 0x800 = 0x4000): longer English would stop the game at
   boot. Buffer and limit raised to 0xF800 (the start-up allocator has 1.6 MB unused, read from a save state).
2. The program's own Japanese words: "または" (or) and "トピック" (Topic), replaced in place.

patch(elf_bytes, widths) -> new bytes (same size).
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ps2"))
from mipsasm import assemble  # noqa: E402

LOAD, FILE0 = 0x100000, 0x1000
CAVE, CAVE_SIZE = 0x21ACB8, 904
DRAW_SITE, DRAW_BACK = 0x11515C, 0x115130      # b 0x115130 / li t7,12  ->  j draw_w / nop
MEAS_SITE, MEAS_BACK = 0x115204, 0x1151F0      # li t7,12 / li t6,100 / b / mult  ->  j meas_w / li t6,100
MEAS_DONE = 0x114AA0                           # where the original goes with the width in t7 (b + mflo t7)
CACHE_SITES = {0x1004BC: (0x24044000, 0x3404F800),    # addiu a0,zero,0x4000 -> ori a0,zero,0xF800 (alloc)
               0x110538: (0x24054000, 0x3405F800)}    # addiu a1,zero,0x4000 -> ori a1,zero,0xF800 (limit)
CACHE_SIZE = 0xF800
SPACE_SITE = 0x115128                          # li t7,12 (space, drawing) -> li t7,<space width>
ORIG = {SPACE_SITE: (0x240F000C, 0x240F0016), DRAW_SITE: (0x1000FFF4, 0x240F000C), MEAS_SITE: (0x240F000C, 0x240E0064)}
STRINGS = [("%060または".encode("cp932"), b"%060or"), ("トピック".encode("cp932"), b"Topic")]


def at(a):
    return a - LOAD + FILE0


def patch(elf, widths):
    b = bytearray(elf)
    for site, words in ORIG.items():
        if struct.unpack_from("<2I", b, at(site)) != words:
            raise SystemExit("program patch: unexpected code at %x" % site)
    table = CAVE
    code = CAVE + 256
    src = """
draw_w:
    lui t7, %hi(TABLE)
    addu t7, t7, s0
    lbu t7, %lo(TABLE)(t7)
    j DRAW_BACK
    nop
meas_w:                  # t3 = text scale (percent), t6 = 100, s0 = letter
    lui t7, %hi(TABLE)
    addu t7, t7, s0
    lbu t7, %lo(TABLE)(t7)
    mult t7, t3, t7      # EE 3-operand form (as the original 0x016F7818): the product lands in t7
    div t7, t6
    mflo t7
    slti t6, t3, 100     # drawing adds 1 px after each letter (not space) when the scale is below 100
    beq t6, zero, meas_done
    addiu t6, zero, 32
    beq s0, t6, meas_done
    nop
    addiu t7, t7, 1
meas_done:
    j MEAS_DONE
    addiu t6, zero, 100
"""
    ext = {"TABLE": table, "DRAW_BACK": DRAW_BACK, "MEAS_BACK": MEAS_BACK, "MEAS_DONE": MEAS_DONE}
    asm, labels = assemble(src, origin=code, extern=ext, ee=True)
    assert 256 + len(asm) <= CAVE_SIZE
    b[at(table):at(table) + 256] = bytes(min(255, max(1, w)) for w in widths)
    b[at(code):at(code) + len(asm)] = asm
    jd, _ = assemble("j %d\nnop" % labels["draw_w"], origin=DRAW_SITE, ee=True)
    b[at(DRAW_SITE):at(DRAW_SITE) + 8] = jd
    jm, _ = assemble("j %d\naddiu t6, zero, 100" % labels["meas_w"], origin=MEAS_SITE, ee=True)
    b[at(MEAS_SITE):at(MEAS_SITE) + 8] = jm
    struct.pack_into("<I", b, at(SPACE_SITE), 0x240F0000 | widths[0x20])
    for site, (old, new) in CACHE_SITES.items():
        if struct.unpack_from("<I", b, at(site))[0] != old:
            raise SystemExit("program patch: unexpected code at %x" % site)
        struct.pack_into("<I", b, at(site), new)
    for old, new in STRINGS:
        i = b.find(old)
        if i < 0 or b.find(old, i + 1) >= 0:
            raise SystemExit("program patch: %r not found once" % old)
        b[i:i + len(old)] = new + bytes(len(old) - len(new))
    return bytes(b)
