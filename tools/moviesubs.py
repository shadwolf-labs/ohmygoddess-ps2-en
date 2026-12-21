#!/usr/bin/env python3
r"""
Movie subtitles, drawn by the game over each movie frame (the movie itself is not re-encoded). Ported from
Gunbuster PS2's tools/moviesubs.py: the same SHADE movie library ("ps2_mpeg.cpp", PsIIlibmpeg 3000) is in this game,
found by comparing code (NOTES.md "Movie player"). One movie: MOVIE/MOV0000.PSS, the ending staff roll.

How the player shows a frame: the decoder thread (FUN_001d8d20) decodes each picture into one of 2 slots;
for each slot it built, at the first picture, two DMA packets (one per TV field, FUN_001d93a0) that upload
the picture as a 768-wide texture (GS block 0x1800) and draw it as one sprite into the field's frame buffer
(640 x 224, context 1, XYOFFSET 1728 / 1936). The vertical-blank handler (FUN_001d9710) sends a finished
slot's field packets. Both fields show the same picture (224 rows, doubled by the TV).

Three hooks (call sites replaced with jal to our code):
  SUB_INIT  0x1D8324 (FUN_001d8300's "decode MPEG2 === %d" debug print, at every movie start): frame
            counter 0, the (only) movie's list.
  SUB_CLOSE 0x1D96D4 (FUN_001d93a0's last call, sceGifPkEnd-like FUN_001ebaa8): turns the packet's final
            END tag into CNT and appends NEXT -> our PREFIX for that slot. PREFIX (built here, static)
            uploads our font (4-bit, 128 x 256) and its 16 colours into GS pages 140-142 (the game's Z
            buffer: the movie keeps ZMSK on and never touches it; the game clears it every frame), sets
            TEX0/TEX1/ALPHA/PRIM for blended sprites, then NEXT -> DYN of the slot.
  SUB_FRAME 0x1D8EDC (FUN_001daaa0, "slot decoded"): counts the frame and writes DYN for that slot: an END
            tag with one sprite per letter (and black boxes) for the subtitles due at this frame.
Coordinates: x in screen pixels (0-639), y in field rows (0-223; one row = 2 TV lines).

Our block (code + data) is a second program segment at ORG, just after the game's .bss (end 0x2ECAC4);
the heap start (0x1001E4/EC), the free-memory sum (0x1D1200/10) and the sbrk start word (0x228844) move after
it. The voice subtitles (tools/voicesubs.py) are appended to the same block (apply(elf, extra)).

Subtitles: script/movies.json {"MOV0000": [[start, end, "English"], ...]}, times in seconds or "m:ss.s";
an optional 4th item {"y": row, "box": [x0, y0, x1, y1], "top": true}. 29.97 frames a second.

  python -X utf8 tools/moviesubs.py preview MOV0000 [SECONDS ...]   -> work/movies/subprev/*.png
  from moviesubs import apply; elf = apply(elf)                     in tools/build.py
"""
import json
import os
import re
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import mipsasm  # noqa: E402
from game import ROOT  # noqa: E402

SUBS = os.path.join(ROOT, "script", "movies.json")
TTF = os.path.join(HERE, "from_ps1", "fonts", "DejaVuSans-Bold.ttf")

MOVIES = ["MOV0000"]          # the only movie (index 0)
FPS = 30000 / 1001
SCROLL_ROWS = 1.3389 / 2    # the staff roll moves up 1.3389 TV lines a frame (measured, tools/credits.py)

# --- the font: rendered at full TV resolution, then squeezed to half height (one field row = 2 lines)
PX = 21             # letter size (TV pixels)
OUT = 2             # outline (TV pixels)
GH = 16             # glyph cell height in field rows (32 TV lines)
LINE = 13           # line step (field rows)
BOTTOM = 196        # top of the last line's cell (field rows): in the bottom black bar (rows 184-223)
TOP = 6             # top of the first line for "top" subtitles
WRAP = 580          # widest line (pixels)
CENTRE = 320
MAXL = 254          # sprites per frame (DYN holds 2 + 2 * MAXL quadwords)
FONT_W, FONT_H = 128, 256
X0, Y0 = 1728, 1936     # the movie's XYOFFSET_1 (0x6C00 / 16, 0x7908 / 16)
FONT_TBP = 140 * 32     # GS block of the font (page 140), CLUT at page 142
CLUT_CBP = 142 * 32
BOX_CODE = 127      # glyph entry of a solid black block

# --- the program
ORG = 0x2ECB00
OLD_END = 0x2ECAC4
ELF_BASE = 0x100000 - 0x1000
PRINT = 0x1BEA88        # the debug print
PK_CLOSE = 0x1EBAA8
SLOT_DONE = 0x1DAAA0
HOOKS = {0x1D8324: (0x0C000000 | PRINT >> 2, "sub_init"),
         0x1D96D4: (0x0C000000 | PK_CLOSE >> 2, "sub_close"),
         0x1D8EDC: (0x0C000000 | SLOT_DONE >> 2, "sub_frame")}
# end of the game's data as the start-up code uses it: lui/addiu pairs and the sbrk pointer
END_PAIRS = [(0x1001E4, 0x1001EC), (0x1D1200, 0x1D1210)]
END_WORD = 0x228844
# main thread stack (entry: SetupThread a1 = base, a2 = size) and the "stack + 4 KB" the free-memory sum
# subtracts (0x1D1204/08): base goes up, sizes go down by our block's size
STACK_PAIRS = [(0x1001B0, 0x1001C4, 0x1F40000), (0x1001B4, 0x1001C8, 0xC0000), (0x1D1204, 0x1D1208, 0xC1000)]
SLOT_BASE = 0x2E1A54    # word: slot 0's packets (slots 0x66940 bytes apart); queue at 0x2E1A50
SLOT_SIZE = 0x66940
DYN_SIZE = 16 * (2 + 2 * MAXL)


def at(addr):
    return addr - ELF_BASE


# ---------------------------------------------------------------------------------------------- font
def palette():
    """16 (brightness, opacity): 0 see-through, 1-4 black at 1/4..1 opacity, 5-15 grey..white."""
    return [(0.0, 0.0)] + [(0.0, a / 4) for a in range(1, 5)] + [(l / 10, 1.0) for l in range(0, 11)]


def render_glyph(ch, font):
    from PIL import Image, ImageDraw, ImageFilter
    S = 8
    box = font.getbbox(ch)
    adv = font.getlength(ch) / S
    w = max(1, int(np.ceil(max(adv, box[2] / S))) + 2 * OUT + 2)
    big = Image.new("L", (w * S, 2 * GH * S), 0)
    ImageDraw.Draw(big).text(((OUT + 1) * S, int((OUT + PX * 1.0) * S)), ch, font=font, fill=255, anchor="ls")
    fill = np.asarray(big.resize((w, GH), Image.LANCZOS), dtype=np.float32) / 255
    ring = big.filter(ImageFilter.MaxFilter(2 * OUT * S + 1))
    edge = np.asarray(ring.resize((w, GH), Image.LANCZOS), dtype=np.float32) / 255
    alpha = np.clip(np.maximum(edge, fill), 0, 1)
    lum = np.where(alpha > 0.01, fill / np.maximum(alpha, 0.01), 0)
    pal = palette()
    pa = np.array([p[1] for p in pal]), np.array([p[0] * p[1] for p in pal])
    d = (alpha[..., None] - pa[0]) ** 2 + (lum[..., None] * alpha[..., None] - pa[1]) ** 2
    idx = d.argmin(axis=2).astype(np.uint8)
    cols = np.nonzero(idx.any(axis=0))[0]
    if len(cols) == 0:
        return np.zeros((GH, 0), np.uint8), int(round(adv)), 0
    x0 = int(cols.min())
    return idx[:, x0:cols.max() + 1], int(round(adv)), x0 - (OUT + 1)


_FONT = []


def build_font():
    """-> font texture (FONT_H x FONT_W indices), glyph table {code: (u, v, w, adv, xoff)}."""
    if _FONT:
        return _FONT[0]
    from PIL import ImageFont
    font = ImageFont.truetype(TTF, PX * 8)
    tex = np.zeros((FONT_H, FONT_W), np.uint8)
    table = {}
    u = v = 0
    for code in range(32, 127):
        img, adv, xoff = render_glyph("\u00a9" if code == 126 else chr(code), font)   # '~' slot = (c) sign
        w = img.shape[1]
        if w == 0:
            table[code] = (0, 0, 0, adv, 0)
            continue
        if u + w > FONT_W:
            u, v = 0, v + GH
        assert v + GH <= FONT_H, "font texture full"
        tex[v:v + GH, u:u + w] = img
        table[code] = (u, v, w, adv, xoff)
        u += w + 1
    if u + 4 > FONT_W:
        u, v = 0, v + GH
    tex[v:v + 4, u:u + 4] = 4
    table[BOX_CODE] = (u + 1, v + 1, 0, 0, 0)
    _FONT.append((tex, table))
    return tex, table


# ---------------------------------------------------------------------------------------------- text
def seconds(t):
    if isinstance(t, (int, float)):
        return float(t)
    m = re.match(r"^(\d+):(\d+(?:\.\d+)?)$", t)
    return int(m.group(1)) * 60 + float(m.group(2)) if m else float(t)


def clean(text):
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("…", "..."), ("\u00a9", "~"),
                 ("—", "--"), ("–", "-"), ("é", "e")):
        text = text.replace(a, b)
    bad = [c for c in text if not (32 <= ord(c) < 127 or c == "\n")]
    if bad:
        raise SystemExit("moviesubs: letters not in the font: %r in %r" % (bad, text))
    return text


def width(line, table):
    return sum(table[ord(c)][3] for c in line)


def wrap(text, table, limit=WRAP, max_lines=2):
    """Balanced wrap: fewest lines, then the most even split."""
    out = []
    for para in clean(text).split("\n"):
        words = para.split()
        if width(para, table) <= limit or len(words) < 2:
            out.append(para)
            continue
        best = None
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            wa, wb = width(a, table), width(b, table)
            if wa <= limit and wb <= limit:
                score = abs(wa - wb) + (0 if wa <= wb else 20)
                if best is None or score < best[0]:
                    best = (score, a, b)
        if best is None:
            raise SystemExit("moviesubs: line too long for 2 lines: %r" % para)
        out += [best[1], best[2]]
    if len(out) > max_lines:
        raise SystemExit("moviesubs: more than %d lines: %r" % (max_lines, text))
    return out


def layout(item, table):
    """One subtitle -> (start frame, end frame, [("box", x0, y0, x1, y1) | ("text", x, y, line)])."""
    start, end, text = item[:3]
    opt = item[3] if len(item) > 3 else {}
    f0, f1 = int(round(seconds(start) * FPS)), int(round(seconds(end) * FPS))
    assert f1 > f0, item
    if "parts" in opt:                      # ready-made parts: ["box", x0, y0, x1, y1] / ["text", x, y, line]
        for q in opt["parts"]:
            if q[0] == "text":
                clean(q[3])
        return f0, f1, [tuple(q) for q in opt["parts"]]
    parts = []
    if "box" in opt:
        parts.append(("box",) + tuple(opt["box"]))
    lines = wrap(text, table, opt.get("wrap", WRAP)) if text else []
    if opt.get("top"):
        y = opt.get("y", TOP)
    else:
        y = opt.get("y", BOTTOM) - LINE * (len(lines) - 1)
    for line in lines:
        w = width(line, table)
        x = opt["x"] if "x" in opt else CENTRE - w // 2
        parts.append(("text", x, y, line))
        y += LINE
    return f0, f1, parts


def records(subs, table):
    """One movie's list -> bytes: per subtitle u16 start, end, size, parts; then its parts:
    text = x + X0, y + Y0, letters, letters (padded to even); box = x0 + X0, y0 + Y0, 0x8000, x1 + X0,
    y1 + Y0. Ends with start 0xFFFF. Sorted by start; overlapping subtitles are all drawn."""
    out = bytearray()
    for f0, f1, parts, scroll in sorted((layout(it, table) + (bool(len(it) > 3 and it[3].get("scroll")),)
                                         for it in subs), key=lambda r: r[0]):
        body = bytearray()
        for p in parts:
            if p[0] == "box":
                body += struct.pack("<5H", p[1] + X0, p[2] + Y0, 0x8000, p[3] + X0, p[4] + Y0)
            else:
                chars = p[3].encode("ascii")
                body += struct.pack("<3H", p[1] + X0, p[2] + Y0, len(chars)) + chars + (b"\0" if len(chars) % 2 else b"")
        out += struct.pack("<4H", f0, f1, 8 + len(body), len(parts) | (0x8000 if scroll else 0)) + body
    return bytes(out + struct.pack("<4H", 0xFFFF, 0xFFFF, 8, 0))


def load():
    if not os.path.exists(SUBS):
        return {}
    data = json.load(open(SUBS, encoding="utf-8"))
    out = {k: [it for it in v if not isinstance(it, str)] for k, v in data.items() if not k.startswith("_") and v}
    return out


# ---------------------------------------------------------------------------------------------- GS packets
def gif_tag(nloop, eop, flg, nreg, regs):
    return struct.pack("<QQ", nloop | (eop << 15) | (flg << 58) | (nreg << 60), regs)


def ad(reg, value):
    return struct.pack("<QQ", value, reg)


def dma_tag(qwc, tid, addr=0):
    return struct.pack("<IIQ", qwc | (tid << 28), addr, 0)


def upload(dbp, dbw, psm, w, h):
    return (gif_tag(4, 0, 0, 1, 0xE) + ad(0x50, (dbp << 32) | (dbw << 48) | (psm << 56)) + ad(0x51, 0)
            + ad(0x52, w | (h << 32)) + ad(0x53, 0))


def tex0():
    return (FONT_TBP | (FONT_W // 64 << 14) | (0x14 << 20) | (7 << 26) | (8 << 30) | (1 << 34) | (1 << 35)
            | (CLUT_CBP << 37) | (1 << 61))


def prefix(font_addr, font_qwc, dyn_addr):
    """Static chain: upload font + colours, drawing state; ends with NEXT -> dyn_addr."""
    head = upload(FONT_TBP, FONT_W // 64, 0x14, FONT_W, FONT_H) + gif_tag(font_qwc, 0, 2, 0, 0)
    out = dma_tag(len(head) // 16, 1) + head + dma_tag(font_qwc, 3, font_addr)
    clut = b"".join(struct.pack("<4B", *(int(round(l * 255)),) * 3, int(round(a * 128))) for l, a in palette())
    env = [(0x3F, 0),                       # TEXFLUSH
           (0x14, 0),                       # TEX1_1: nearest
           (0x06, tex0()),                  # TEX0_1 (loads the colours)
           (0x42, 0x44),                    # ALPHA_1: (Cs - Cd) * As + Cd
           (0x00, 6 | (1 << 4) | (1 << 6) | (1 << 8))]   # PRIM: sprite, textured, blended, UV
    body = (upload(CLUT_CBP, 1, 0, 8, 2) + gif_tag(4, 0, 2, 0, 0) + clut
            + gif_tag(len(env), 1, 0, 1, 0xE) + b"".join(ad(r, v) for r, v in env))
    out += dma_tag(len(body) // 16, 1) + body + dma_tag(0, 2, dyn_addr)
    return out


def font_bytes(tex):
    lo, hi = tex[:, 0::2], tex[:, 1::2]
    return (lo | (hi << 4)).astype(np.uint8).tobytes()


def glyph_bytes(table):
    out = bytearray(128 * 8)
    for c, (u, v, w, adv, xoff) in table.items():
        struct.pack_into("<HHBbBB", out, 8 * c, u, v, w, xoff, adv, 0)
    return bytes(out)


# ---------------------------------------------------------------------------------------------- code
CODE = r"""
sub_init:                           # replaces a debug print at movie start
    addiu t0, zero, 0               # one movie
    sltiu t1, t0, NMOV
    beq t1, zero, init_set
    addiu t4, zero, 0
    sll t0, t0, 2
    lui t2, %hi(MOVTAB)
    addu t2, t2, t0
    lw t4, %lo(MOVTAB)(t2)
init_set:
    lui t2, %hi(CUR)
    sw t4, %lo(CUR)(t2)
    lui t2, %hi(FRAME)
    sw zero, %lo(FRAME)(t2)
    lui t5, %hi(DYNU)
    addiu t5, t5, %lo(DYNU)
    lui t7, 0x7000
    sw t7, 0(t5)
    sw zero, 4(t5)
    sw zero, 8(t5)
    sw zero, 12(t5)
    sw t7, DYN_SIZE(t5)
    sw zero, DYN_SIZE+4(t5)
    sw zero, DYN_SIZE+8(t5)
    sw zero, DYN_SIZE+12(t5)
    addiu v1, zero, 0x64            # FlushCache(0): our static chains and font out to memory
    addiu a0, zero, 0
    .word 0x0000000c                # syscall
    jr ra
    nop

sub_close:                          # a0 = packet builder (cur, start, open tag)
    addiu sp, sp, -32
    sd ra, 0(sp)
    sd a0, 8(sp)
    lw t0, 8(a0)
    jal PK_CLOSE
    sw t0, 16(sp)
    ld a0, 8(sp)
    lw t0, 16(sp)
    beq t0, zero, close_out
    nop
    lw t1, 0(t0)                    # END -> CNT
    lui t2, 0x8fff
    ori t2, t2, 0xffff
    and t1, t1, t2
    lui t2, 0x1000
    or t1, t1, t2
    sw t1, 0(t0)
    lui t3, %hi(SLOT_BASE)
    lw t3, %lo(SLOT_BASE)(t3)
    lui t4, 0x0fff
    ori t4, t4, 0xffff
    and t5, t0, t4
    and t3, t3, t4
    subu t5, t5, t3
    lui t6, %hi(SLOT_SIZE)
    addiu t6, t6, %lo(SLOT_SIZE)
    divu t5, t6
    mflo t5
    sltiu t6, t5, 2
    beq t6, zero, close_out
    nop
    lui t6, %hi(PREFIX)
    addiu t6, t6, %lo(PREFIX)
    beq t5, zero, close_tag
    nop
    addiu t6, t6, PREFIX_SIZE
close_tag:
    lw t7, 0(a0)
    lui t8, 0x2000
    sw t8, 0(t7)                    # NEXT -> PREFIX of this slot
    sw t6, 4(t7)
    sw zero, 8(t7)
    sw zero, 12(t7)
    addiu t7, t7, 16
    sw t7, 0(a0)
close_out:
    ld ra, 0(sp)
    jr ra
    addiu sp, sp, 32

sub_frame:                          # a0 = slot queue (0x2cdd90); then FUN_002142a8
    addiu sp, sp, -16
    sd ra, 0(sp)
    sd a0, 8(sp)
    lw t0, 8(a0)                    # slot being finished
    lui t1, %hi(FRAME)
    lw t2, %lo(FRAME)(t1)
    addiu t3, t2, 1
    sw t3, %lo(FRAME)(t1)
    lui t1, %hi(DYNU)
    addiu t1, t1, %lo(DYNU)
    beq t0, zero, frame_slot
    nop
    addiu t1, t1, DYN_SIZE
frame_slot:
    addiu t6, t1, 32                # sprite data
    addiu t7, zero, 0               # sprites
    lui t8, %hi(CUR)
    lw t8, %lo(CUR)(t8)
    beq t8, zero, frame_done
    nop
sub_loop:
    lhu a1, 0(t8)                   # start
    ori a2, zero, 0xffff
    beq a1, a2, frame_done
    sltu a3, t2, a1
    bne a3, zero, frame_done
    lhu a1, 2(t8)                   # end
    sltu a3, t2, a1
    beq a3, zero, sub_next
    lhu v0, 6(t8)                   # parts (bit 15: scrolls)
    addiu v1, t8, 8
    andi a3, v0, 0x8000
    beq a3, zero, part_loop
    move a0, zero                   # a0 = rows scrolled up since the start
    andi v0, v0, 0x7fff
    lhu a3, 0(t8)
    subu a3, t2, a3
    lui a0, %hi(SCROLL)
    lw a0, %lo(SCROLL)(a0)
    mult a3, a0
    mflo a0
    sra a0, a0, 16
part_loop:
    beq v0, zero, sub_next
    addiu v0, v0, -1
    lhu a1, 0(v1)                   # x (+X0)
    lhu a2, 2(v1)                   # y (+Y0)
    subu a2, a2, a0
    lhu a3, 4(v1)                   # letters, or 0x8000 = box
    andi t9, a3, 0x8000
    bne t9, zero, part_box
    addiu v1, v1, 6
char_loop:
    beq a3, zero, char_end
    lbu t9, 0(v1)
    addiu v1, v1, 1
    addiu a3, a3, -1
    sll t9, t9, 3
    lui t3, %hi(GLYPHS)
    addu t3, t3, t9
    addiu t3, t3, %lo(GLYPHS)
    lbu t4, 4(t3)                   # w
    lb t5, 5(t3)                    # xoff
    beq t4, zero, char_adv
    sltiu t9, t7, MAXL
    beq t9, zero, char_adv
    addu t5, a1, t5                 # x0 = pen + xoff
    sll t5, t5, 4
    sll t9, a2, 4
    sll t9, t9, 16
    or t5, t5, t9                   # XYZ2 low word (x0, y0)
    lhu t0, 0(t3)                   # u
    lhu t9, 2(t3)                   # v
    sll t0, t0, 4
    sll t9, t9, 4
    sll t9, t9, 16
    or t0, t0, t9                   # UV (u, v)
    sw t0, 0(t6)
    sw zero, 4(t6)
    sw t5, 8(t6)
    sw zero, 12(t6)
    sll t9, t4, 4                   # w * 16
    addu t0, t0, t9
    lui t9, GH16
    addu t0, t0, t9                 # UV (u + w, v + GH)
    sll t9, t4, 4
    addu t5, t5, t9
    lui t9, GH16
    addu t5, t5, t9                 # XYZ2 (x0 + w, y0 + GH)
    sw t0, 16(t6)
    sw zero, 20(t6)
    sw t5, 24(t6)
    sw zero, 28(t6)
    addiu t6, t6, 32
    addiu t7, t7, 1
char_adv:
    lbu t4, 6(t3)                   # advance
    b char_loop
    addu a1, a1, t4
char_end:
    andi t9, v1, 1                  # letters padded to even
    b part_loop
    addu v1, v1, t9
part_box:
    lhu t4, 0(v1)                   # x1 (v1 is already past x0, y0, 0x8000)
    lhu t5, 2(v1)                   # y1
    subu t5, t5, a0
    addiu v1, v1, 4
    sltiu t9, t7, MAXL
    beq t9, zero, part_loop
    lui t0, %hi(BOXUV)
    lw t0, %lo(BOXUV)(t0)
    sll a1, a1, 4
    sll a2, a2, 4
    sll a2, a2, 16
    or a1, a1, a2
    sll t4, t4, 4
    sll t5, t5, 4
    sll t5, t5, 16
    or t4, t4, t5
    sw t0, 0(t6)
    sw zero, 4(t6)
    sw a1, 8(t6)
    sw zero, 12(t6)
    sw t0, 16(t6)
    sw zero, 20(t6)
    sw t4, 24(t6)
    sw zero, 28(t6)
    addiu t6, t6, 32
    b part_loop
    addiu t7, t7, 1
sub_next:
    lhu a1, 4(t8)
    b sub_loop
    addu t8, t8, a1
frame_done:
    lui t9, 0x7000                  # END tag, qwc = 1 + 2 * sprites (none: qwc 0)
    beq t7, zero, frame_tag
    addiu t0, zero, 0
    sll t0, t7, 1
    addiu t0, t0, 1
frame_tag:
    or t9, t9, t0
    sw t9, 0(t1)
    sw zero, 4(t1)
    sw zero, 8(t1)
    sw zero, 12(t1)
    ori t9, t7, 0x8000              # GIF tag: NLOOP sprites, EOP, REGLIST, 4 regs UV XYZ2 UV XYZ2
    sw t9, 16(t1)
    lui t9, 0x4400
    sw t9, 20(t1)
    ori t9, zero, 0x5353
    sw t9, 24(t1)
    sw zero, 28(t1)
    ld ra, 0(sp)
    ld a0, 8(sp)
    j SLOT_DONE
    addiu sp, sp, 16
"""


def block(subs):
    """-> (bytes of our block at ORG, {label: address})."""
    tex, table = build_font()
    ext = {"NMOV": len(MOVIES), "DYN_SIZE": DYN_SIZE, "PK_CLOSE": PK_CLOSE,
           "SLOT_BASE": SLOT_BASE, "SLOT_SIZE": SLOT_SIZE, "SLOT_DONE": SLOT_DONE, "MAXL": MAXL, "GH16": GH * 16}
    # layout: code | vars | glyphs | movie table | lists | (align 16) prefix x2 | font | dyn x2
    dummy = dict(ext, MOVTAB=0, CUR=0, FRAME=0, DYNU=0, PREFIX=0, PREFIX_SIZE=0, GLYPHS=0, BOXUV=0, SCROLL=0)
    code_len = len(mipsasm.assemble(CODE, ORG, dummy, ee=True)[0])
    a = ORG + ((code_len + 15) & ~15)
    cur, frame, boxuv, scroll = a, a + 4, a + 8, a + 12
    a += 16
    glyphs = a
    a += 128 * 8
    movtab = a
    a += 4 * len(MOVIES)
    lists = {}
    blob = bytearray()
    for name, items in subs.items():
        if name not in MOVIES:
            raise SystemExit("moviesubs: unknown movie %s" % name)
        lists[name] = a + len(blob)
        blob += records(items, table)
    a += len(blob)
    a = (a + 127) & ~127
    fb = font_bytes(tex)
    psize = len(prefix(0, len(fb) // 16, 0))
    pre = a
    a += 2 * psize
    a = (a + 127) & ~127
    font = a
    a += len(fb)
    a = (a + 127) & ~127
    dyn = a
    a += 2 * DYN_SIZE
    end = (a + 255) & ~255
    ext.update(MOVTAB=movtab, CUR=cur, FRAME=frame, DYNU=dyn | 0x20000000, PREFIX=pre, PREFIX_SIZE=psize,
               GLYPHS=glyphs, BOXUV=boxuv, SCROLL=scroll)
    code, labels = mipsasm.assemble(CODE, ORG, ext, ee=True)
    out = bytearray(end - ORG)

    def put(addr, data):
        out[addr - ORG:addr - ORG + len(data)] = data
    put(ORG, code)
    bu, bv = table[BOX_CODE][:2]
    put(boxuv, struct.pack("<I", ((bu * 16 + 8) | ((bv * 16 + 8) << 16))))
    put(glyphs, glyph_bytes(table))
    put(scroll, struct.pack("<I", int(round(SCROLL_ROWS * 65536))))
    put(movtab, b"".join(struct.pack("<I", lists.get(n, 0)) for n in MOVIES))
    put(movtab + 4 * len(MOVIES), bytes(blob))
    put(pre, prefix(font, len(fb) // 16, dyn) + prefix(font, len(fb) // 16, dyn + DYN_SIZE))
    put(font, fb)
    for k in range(2):
        put(dyn + k * DYN_SIZE, dma_tag(0, 7))
    labels.update(end=end)
    return bytes(out), labels


def apply(elf, subs=None, extra=None):
    """Add our block as a second program segment, hook the movie player, move the heap after the block."""
    subs = load() if subs is None else subs
    b = bytearray(elf)
    if subs:
        data, labels = block(subs)
        end = labels["end"]
    else:                                       # no movie subtitles: the block holds only the extra code
        data, labels, end = b"", {}, ORG
    for site, (word, name) in (HOOKS.items() if subs else ()):
        if struct.unpack_from("<I", b, at(site))[0] != word:
            raise SystemExit("moviesubs: unexpected code at %x" % site)
        struct.pack_into("<I", b, at(site), 0x0C000000 | labels[name] >> 2)
    if extra:                                   # more of our code after the block (voice subtitles)
        more, sites = extra(end)
        for site, (old, new) in sites.items():
            if struct.unpack_from("<I", b, at(site))[0] != old:
                raise SystemExit("moviesubs: unexpected code at %x (extra)" % site)
            struct.pack_into("<I", b, at(site), new)
        data = data + more
        end = (ORG + len(data) + 255) & ~255
    if not data:
        return elf
        data = data + bytes(end - ORG - len(data))
    hi, lo = (end + 0x8000) >> 16, end & 0xFFFF
    for lui, addiu in END_PAIRS:
        w1, w2 = struct.unpack_from("<2I", b, at(lui))[0], struct.unpack_from("<I", b, at(addiu))[0]
        assert w1 & 0xFFFF == (OLD_END + 0x8000) >> 16 and w2 & 0xFFFF == (OLD_END & 0xFFFF), hex(lui)
        struct.pack_into("<I", b, at(lui), (w1 & 0xFFFF0000) | hi)
        struct.pack_into("<I", b, at(addiu), (w2 & 0xFFFF0000) | lo)
    assert struct.unpack_from("<I", b, at(END_WORD))[0] == OLD_END
    struct.pack_into("<I", b, at(END_WORD), end)
    # Give the game's memory pool its original size back: the block is taken from the main thread's stack
    # (0x1F40000-0x2000000, 768 KB reserved, at most ~4.5 KB ever used - measured, NOTES.md) instead.
    # Without this, stage 3 of Area 2A ran out of memory (disc read buffer NULL -> TLB miss at 0x1D1B28).
    give = (end - OLD_END + 0xFFF) & ~0xFFF
    for lui, addiu, old in STACK_PAIRS:
        w1, w2 = struct.unpack_from("<I", b, at(lui))[0], struct.unpack_from("<I", b, at(addiu))[0]
        assert w1 >> 26 == 0x0F and (w1 & 0xFFFF) << 16 == old & 0xFFFF0000 and w2 & 0xFFFF == old & 0xFFFF, \
            hex(lui)
        new = old + give if lui == STACK_PAIRS[0][0] else old - give
        struct.pack_into("<I", b, at(lui), (w1 & 0xFFFF0000) | ((new + 0x8000) >> 16))
        struct.pack_into("<I", b, at(addiu), (w2 & 0xFFFF0000) | (new & 0xFFFF))
    # second PT_LOAD
    phoff, = struct.unpack_from("<I", b, 0x1C)
    phnum, = struct.unpack_from("<H", b, 0x2C)
    assert phnum == 1 and b[phoff + 32:phoff + 64] == bytes(32)
    off = (len(b) + 15) & ~15
    b += bytes(off - len(b)) + data
    struct.pack_into("<8I", b, phoff + 32, 1, off, ORG, ORG, len(data), len(data), 7, 0x10)
    struct.pack_into("<H", b, 0x2C, 2)
    print("movie subtitles: %d movies, block 0x%x-0x%x (%d bytes)" % (len(subs), ORG, end, len(data)))
    return bytes(b)


# ---------------------------------------------------------------------------------------------- preview
def simulate(img, items, t, table, tex):
    """Draw the subtitles due at time t onto img (448 x 640 x 3 float, TV lines), as the GS does per field."""
    pal = palette()
    al = np.array([p[1] for p in pal])
    lu = np.array([p[0] for p in pal]) * 255
    f = int(round(t * FPS))
    for it in items:
        f0, f1, parts = layout(it, table)
        if not f0 <= f < f1:
            continue
        dy = ((f - f0) * int(round(SCROLL_ROWS * 65536))) >> 16 if len(it) > 3 and it[3].get("scroll") else 0
        for p in parts:
            if p[0] == "box":
                img[max(0, 2 * (p[2] - dy)):max(0, 2 * (p[4] - dy)), p[1]:p[3]] = 0
                continue
            pen, y = p[1], p[2] - dy
            if y < 0:
                continue
            for c in p[3]:
                u, v, w, adv, xoff = table[ord(c)]
                if w:
                    g = np.repeat(tex[v:v + GH, u:u + w], 2, axis=0)
                    a, l = al[g][..., None], lu[g][..., None]
                    x = pen + xoff
                    reg = img[2 * y:2 * y + 2 * GH, x:x + w]
                    reg[:] = reg * (1 - a[:reg.shape[0], :reg.shape[1]]) + (l * a)[:reg.shape[0], :reg.shape[1]]
                pen += adv


def preview(name, times):
    from PIL import Image
    sys.path.insert(0, os.path.join(HERE, "ps2"))
    tex, table = build_font()
    items = load().get(name, [])
    out = os.path.join(ROOT, "work", "movies", "subprev")
    os.makedirs(out, exist_ok=True)
    if not times:
        times = [(seconds(it[0]) + seconds(it[1])) / 2 for it in items]
    frames = movie_frames(name, times)
    for t, fr in zip(times, frames):
        img = np.asarray(fr.convert("RGB").resize((640, 448)), dtype=np.float32).copy()
        simulate(img, items, t, table, tex)
        p = os.path.join(out, "%s_%06.2f.png" % (name, t))
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(p)
    print(out)


def movie_frames(name, times):
    """Frames of the movie at the given times (frame = round(t * FPS)), by ffmpeg from the disc copy in work/disc."""
    import subprocess
    import tempfile
    from PIL import Image
    from game import local_path
    ff = os.environ.get("FFMPEG", r"D:/Claude/SubtitleEdit-Windows-x64/SpeechToText/Purfview-Faster-Whisper-XXL/ffmpeg.exe")
    src = local_path("MOVIE/%s.PSS" % name)
    res = []
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, "work")) as d:
        for k, t in enumerate(times):
            p = os.path.join(d, "%d.png" % k)
            n = int(round(t * FPS))
            subprocess.run([ff, "-v", "error", "-i", src, "-vf", "select=eq(n\\,%d)" % n, "-vsync", "0",
                            "-frames:v", "1", p])
            res.append(Image.open(p).copy() if os.path.exists(p) else Image.new("RGB", (640, 448)))
    return res


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "preview":
        preview(sys.argv[2], [float(x) for x in sys.argv[3:]])
    else:
        print(__doc__)
