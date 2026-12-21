r"""Battle / training result labels in English (NOTES.md "Result labels").

The result screen draws each label from a list of codes in the program (0x29E688.., 8 bytes each: up to 4 codes,
0xFF, unit code). Code c uses the 12-byte record 0x2872E8 + 12c: u16 sheet (1 = GRP 26 with sprite table
GRP 27), s16 sprite index, u16 0, u16 64, u16 width, u16 height; the next code is drawn `width` further right.
Code 0 is skipped, code 1 is a 64-wide blank. Originally single kanji tiles (48x48 drawn 64x64).

We draw each label as ONE English strip (128x48 on the sheet, drawn 192x64 = the 3 old tiles), so the
lists become [code, 0, 0, 0xFF, unit]. Units (回 times, 個 item(s), 秒 sec, %) stay 48x48 tiles.

  python -X utf8 tools/results.py preview     -> work/pics/en_preview/results.png
"""
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pics  # noqa: E402

SHEET, TABLE = 26, 27
RECORDS = 0x2872E8
LISTS = 0x29E688
LOAD, FILE0 = 0x100000, 0x1000

# label code -> (sprite index, English); sprite rects are placed in this order, 2 per row of 48
LABELS = [
    (3, 0, "COUNT"),            # 回数, 個数
    (4, 1, "SUCCESS RATE"),     # 達成率
    (5, 2, "COLLECTED"),        # 集積率 (shown with %)
    (6, 3, "KILL RATE"),        # 撃破率
    (8, 4, "EVASION RATE"),     # 回避率
    (9, 5, "TIME"),             # 時間
    (10, 6, "RATING"),          # 評定
]
LABEL_SIZE, UNIT_SIZE = 18, 16       # letter sizes on the sheet (px; drawn x1.33): longest label fits 144
TOP_SPRITE = 16                 # "TOP" (already English) kept, moved to the last strip slot
UNITS = [(2, 8, "times"), (7, 9, "item(s)"), (0x13, 10, "sec")]   # 回, 個, 秒 (code, sprite, English)
UNIT_W = {7: 72}                # wider tile for "item(s)" (texture px; drawn x1.333 like the 48 px tiles)
PERCENT_SPRITE = 15
# the 8 lists in order (original: 回数/回, 達成率/%, 個数/個, 集積率/%, 撃破率/%, 評定, 時間/秒, 回避率/%)
LIST_CODES = [(3, 2), (4, 0x11), (3, 7), (5, 0x11), (6, 0x11), (10, None), (9, 0x13), (8, 0x11)]
ORIG_LISTS = bytes.fromhex("010203ff02000000" "040506ff11000000" "010703ff07000000" "080906ff11000000"
                           "0c0d06ff11000000" "010f10ffff000000" "010a0bff13000000" "021406ff11000000")


def at(a):
    return a - LOAD + FILE0


def grp(n):
    return open(os.path.join(pics.GRP_DIR, "%04d.bin" % n), "rb").read()


def strip(text, w, h, aspect, size, align="right"):
    """White serif text (size px) with a dark edge, drawn at w*aspect x h then squeezed to w x h (the game
    stretches it back by aspect)."""
    W = int(round(w * aspect))
    f, d = pics.lettering(W, h, [(text, 3, 4, W - 3, h - 4, align)], font=pics.SERIF, outline=2,
                          shadow=False, size=size)
    blank = np.zeros((h, W, 4), np.uint8)
    im = pics.colour_over(blank, f, d, (255, 255, 255), (20, 20, 20))
    return np.array(Image.fromarray(im).resize((w, h), Image.LANCZOS))


def make():
    old_sheet, old_table = grp(SHEET), grp(TABLE)
    src = pics.read(old_sheet)
    pic = np.zeros_like(src)
    ents = [list(struct.unpack_from("<8H", old_table, 16 * i)) for i in range(len(old_table) // 16)]
    slots = [(128 * (k % 2), 48 * (k // 2)) for k in range(8)]
    # labels: 128x48 drawn 192x64 -> horizontal x1.5, vertical x1.333: draw at 144 wide, squeeze to 128
    for k, (_, spr, text) in enumerate(LABELS):
        x, y = slots[k]
        pic[y:y + 48, x:x + 128] = strip(text, 128, 48, 192 / 128 / (64 / 48), LABEL_SIZE)
        ents[spr][:4] = [x, y, 128, 48]
    # TOP kept: its 96x48 pixels moved to the 8th slot
    tx, ty, tw, th = ents[TOP_SPRITE][:4]
    x, y = slots[7]
    pic[y:y + th, x:x + tw] = src[ty:ty + th, tx:tx + tw]
    ents[TOP_SPRITE][:2] = [x, y]
    # units on the bottom row; % moved there too
    x, y = 0, 192
    for code, spr, text in UNITS:
        w = UNIT_W.get(code, 48)
        size = UNIT_SIZE                    # shrink a unit that would not fit its tile
        while size > 10 and ImageFont.truetype(pics.SERIF, size).getlength(text) > w - 8:
            size -= 1
        pic[y:y + 48, x:x + w] = strip(text, w, 48, 1.0, size, "left")
        ents[spr][:4] = [x, y, w, 48]
        x += w
    px, py, pw, ph = ents[PERCENT_SPRITE][:4]
    pic[192:240, x:x + 48] = src[py:py + ph, px:px + pw]
    ents[PERCENT_SPRITE][:2] = [x, 192]
    table = b"".join(struct.pack("<8H", *e) for e in ents)
    return pics.write(pic), table


def patch_elf(elf):
    b = bytearray(elf)
    if bytes(b[at(LISTS):at(LISTS) + len(ORIG_LISTS)]) != ORIG_LISTS:
        raise SystemExit("results: unexpected label lists at %x" % LISTS)
    for k, (code, unit) in enumerate(LIST_CODES):
        b[at(LISTS) + 8 * k:at(LISTS) + 8 * k + 5] = bytes([code, 0, 0, 0xFF, 0xFF if unit is None else unit])
    for code, spr, _ in LABELS:
        r = at(RECORDS + 12 * code)
        sheet, _, z, y64, w, h = struct.unpack_from("<6h", b, r)
        assert sheet == 1 and (w, h) == (64, 64), code
        struct.pack_into("<6h", b, r, 1, spr, z, y64, 192, 64)
    for code, spr, _ in UNITS:
        r = at(RECORDS + 12 * code)
        struct.pack_into("<h", b, r + 2, spr)
        if code in UNIT_W:                  # drawn width (48 px tile -> 64 on screen)
            struct.pack_into("<h", b, r + 8, UNIT_W[code] * 64 // 48)
    return bytes(b)


def changed():
    sheet, table = make()
    return {SHEET: (grp(SHEET), sheet), TABLE: (grp(TABLE), table)}


def preview():
    sheet, table = make()
    rgba = pics.read(sheet)
    out = os.path.join(pics.ROOT, "work", "pics", "en_preview")
    os.makedirs(out, exist_ok=True)
    Image.fromarray(pics.flat(rgba)).resize((512, 512), Image.NEAREST).save(os.path.join(out, "results.png"))
    # mock result screen: label (192x64) + digits + unit, as the game scales them
    ents = [struct.unpack_from("<8H", table, 16 * i) for i in range(len(table) // 16)]
    scr = Image.new("RGB", (640, 448), (10, 10, 30))
    rows = [(LABELS[3][1], UNITS[0][1]), (LABELS[1][1], PERCENT_SPRITE), (LABELS[6][1], None),
            (LABELS[5][1], UNITS[2][1]), (TOP_SPRITE, UNITS[1][1])]
    im = Image.fromarray(pics.flat(rgba, (10, 10, 30)))
    for r, (spr, unit) in enumerate(rows):
        x, y, w, h = ents[spr][:4]
        dw = 192 if w == 128 else (128 if w == 96 else 64)
        scr.paste(im.crop((x, y, x + w, y + h)).resize((dw, 64), Image.BILINEAR), (40, 20 + 84 * r))
        if unit is not None:
            x, y, w, h = ents[unit][:4]
            scr.paste(im.crop((x, y, x + w, y + h)).resize((64, 64), Image.BILINEAR), (420, 20 + 84 * r))
    scr.save(os.path.join(out, "results_screen.png"))
    print(out)


if __name__ == "__main__":
    if sys.argv[1:2] == ["preview"]:
        preview()
