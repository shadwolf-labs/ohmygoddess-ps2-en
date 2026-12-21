"""Strings reached through pointers in files with the game's "fix-up" layout (most DAT files, all SCR files):
u32 n, then n (offset, value) pairs; pair 0's offset = the fix-up list at the end of the file (u32 count, then
the position of every pointer the loader turns into an address).

strings(data) -> {target offset: (text, [pointer positions])} for every pointer whose target is the start
of a zero-ended Shift-JIS string with Japanese in it.
apply(data, table) -> (new bytes, replaced, moved): English for every string whose text is a key of `table`;
in place when it fits (up to the old string's zero), else in a pool inserted before the fix-up list.
"""
import re
import struct

JP = re.compile(r'[぀-ヿ一-鿿！-～　-〿]')


def has_layout(data):
    if len(data) < 16:
        return False
    n = struct.unpack_from("<I", data, 0)[0]
    if not 0 < n < 0x1000 or 4 + 8 * n > len(data):
        return False
    r = struct.unpack_from("<I", data, 4)[0]
    if r + 4 > len(data):
        return False
    c = struct.unpack_from("<I", data, r)[0]
    return r + 4 + 4 * c <= len(data) and len(data) - (r + 4 + 4 * c) < 16


def fixups(data):
    r = struct.unpack_from("<I", data, 4)[0]
    c = struct.unpack_from("<I", data, r)[0]
    return r, [struct.unpack_from("<I", data, r + 4 + 4 * i)[0] for i in range(c)]


def text_at(data, t, limit):
    if not 0 <= t < limit:
        return None
    e = data.find(b"\0", t, limit)
    if e <= t:
        return None
    try:
        s = data[t:e].decode("cp932")
    except UnicodeDecodeError:
        return None
    if not JP.search(s.replace("\x08", "")):
        return None
    if any(ord(c) < 0x20 and c not in "\n\x08\x0c\t\x05\x07" for c in s):
        return None
    return s


def strings(data):
    r, fx = fixups(data)
    fxs = set(fx)
    res = {}
    for p in fx:
        if p + 4 > r:
            continue
        t = struct.unpack_from("<I", data, p)[0]
        s = text_at(data, t, r)
        if s is not None and any(q in fxs for q in range(t - t % 4, t + len(s.encode("cp932")) + 1, 4)):
            continue                     # the "text" holds a pointer: not text
        if s is not None:
            res.setdefault(t, [s, []])[1].append(p)
    return res


def apply(data, table, move=True):
    r, _ = fixups(data)
    out = bytearray(data[:r])
    pool = bytearray()
    replaced = moved = 0
    found = strings(data)
    targets = sorted({struct.unpack_from("<I", data, p)[0] for p in fixups(data)[1] if p + 4 <= r})
    for t, (s, ptrs) in sorted(found.items()):
        if s not in table or table[s] is None:
            continue
        new = table[s].encode("cp932") + b"\0"
        room = data.find(b"\0", t) + 1 - t
        if not move and len(new) > room:
            continue
        replaced += 1
        shared = any(t < x < t + room for x in targets)
        if len(new) <= room and not shared:
            out[t:t + room] = new + bytes(room - len(new))
        else:
            pos = r + len(pool)
            pool += new + bytes(-len(new) % 4)
            for p in ptrs:
                struct.pack_into("<I", out, p, pos)
            moved += 1
    struct.pack_into("<I", out, 4, r + len(pool))
    return bytes(out + pool + data[r:]), replaced, moved
