"""Strings reached through offset tables in DAT/EVT files (see NOTES.md "Text").

Most text files start: u32 n, u32 R (= position of the loader's fix-up list near the end), then tables. Each
string is a zero-ended Shift-JIS string reached by one or more aligned u32 words holding its offset from the
file start (in the fix-up list or not). Candidate pointer words are only those BEFORE the first string
(the tables), so numbers inside the text area are never taken for pointers.

strings(data) -> {offset: (text, [pointer positions])}
apply(data, table, encode) -> (new bytes, replaced, moved): table {Japanese: English (str) or None}; encode(str)
    gives the game bytes. In place when it fits (and no other string starts inside the old one), else in a
    pool inserted just before the fix-up list (word at 4 moved up by the pool size).
"""
import re
import struct

TEXTCH = re.compile(r'[^\x00-\x7f]')


def text_at(data, t, limit):
    e = data.find(b"\0", t, limit)
    if e <= t:
        return None
    try:
        s = data[t:e].decode("cp932")
    except UnicodeDecodeError:
        return None
    if not TEXTCH.search(s):
        return None
    if any(ord(c) < 0x20 and c not in "\n\t\x08" for c in s):
        return None
    if any('\uff61' <= c <= '\uff9f' or '\x80' <= c <= '\x9f' or '\ue000' <= c <= '\uf8ff' for c in s):
        return None                                      # half-width kana / private use: binary noise
    return s


def fixup_pos(data):
    if len(data) < 8:
        return None
    r = struct.unpack_from("<I", data, 4)[0]
    if not 8 <= r <= len(data) - 4:
        return None
    c = struct.unpack_from("<I", data, r)[0]
    if r + 4 + 4 * c > len(data) or len(data) - (r + 4 + 4 * c) >= 16:
        return None
    return r


def strings(data):
    r = fixup_pos(data)
    if r is None:
        return {}
    cand = {}
    for m in re.finditer(rb'[^\x00]+', data[:r]):
        t = m.start()
        if t and data[t - 1] != 0:
            continue
        s = text_at(data, t, r)
        if s is not None:
            cand[t] = s
    if not cand:
        return {}
    first = min(cand)
    c = struct.unpack_from("<I", data, r)[0]
    listed = {struct.unpack_from("<I", data, r + 4 + 4 * i)[0] for i in range(c)}
    res = {}
    for p in sorted(set(range(8, first - 3, 4)) | {q for q in listed if q + 4 <= r}):
        v = struct.unpack_from("<I", data, p)[0]
        if v in cand:
            res.setdefault(v, [cand[v], []])[1].append(p)
    return res


def apply(data, table, encode):
    r = fixup_pos(data)
    found = strings(data)
    starts = sorted(found)
    out = bytearray(data[:r])
    pool = bytearray()
    replaced = moved = 0
    for t in starts:
        s, ptrs = found[t]
        en = table.get(s)
        if en is None:
            continue
        new = encode(en) + b"\0"
        room = data.find(b"\0", t) + 1 - t
        replaced += 1
        if len(new) <= room:
            out[t:t + room] = new + bytes(room - len(new))
        else:
            pos = r + len(pool)
            pool += new + bytes(-len(new) % 4)
            for p in ptrs:
                struct.pack_into("<I", out, p, pos)
            moved += 1
    if pool:
        struct.pack_into("<I", out, 4, r + len(pool))
    return bytes(out + pool + data[r:]), replaced, moved
