"""Japanese strings in the program's data (SLPS_257.43 .data/.rodata/.sdata) and the words that point to them.

strings(elf) -> {address: (text, [pointer word addresses], size of the field (to the next string/zero run))}
A pointer = an aligned u32 anywhere in the data sections equal to the string's address.
"""
import re
import struct
import sys

BASE, FOFF = 0x100000, 0x1000
DATA = (0x218000, 0x24B880)          # .data .. end of .sdata (file-backed)
# strings the scan misses (a non-zero byte right before them); export numbers them after all the others
EXTRA = [0x24A020,                   # 通常 ("Normal", encyclopedia faces; a float 1.0 ends just before it)
         0x23FA78, 0x24A058, 0x24B228]   # プロローグ, 待機, 予兆 (same cause). Keep the order: ids follow it


def addr(off):
    return off - FOFF + BASE


def off(a):
    return a - BASE + FOFF


def text_ok(s):
    if not re.search(r'[\u3040-\u30ff\u4e00-\u9fff\uff01-\uff5e\u3000-\u303f\u2026]', s):
        return False
    if any(ord(c) < 0x20 and c not in "\n\t" for c in s):
        return False
    if any('\uff61' <= c <= '\uff9f' or '\x80' <= c <= '\x9f' or '\ue000' <= c <= '\uf8ff' for c in s):
        return False
    jp = len(re.findall(r'[\u3040-\u30ff\u4e00-\u9fff\u3000-\u303f\uff01-\uff5e\u2026\u201c\u201d\u2015\u2025]', s))
    return jp * 2 >= len(s.replace("\n", ""))


def strings(elf):
    lo, hi = off(DATA[0]), off(DATA[1])
    cand = {}
    for m in re.finditer(rb'[^\x00]+', elf[lo:hi]):
        o = lo + m.start()
        if elf[o - 1] != 0:
            continue
        try:
            s = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        if text_ok(s):
            e = lo + m.end()
            z = e
            while z < hi and elf[z] == 0:
                z += 1
            cand[addr(o)] = (s, z - o)
    refs = {}
    for p in range(lo, hi - 3, 4):
        v = struct.unpack_from("<I", elf, p)[0]
        if v in cand:
            refs.setdefault(v, []).append(addr(p))
    return {a: (s, refs.get(a, []), room) for a, (s, room) in cand.items()}


def extra_strings(elf):
    """EXTRA addresses -> same shape as strings()."""
    lo, hi = off(DATA[0]), off(DATA[1])
    out = {}
    for a in EXTRA:
        o = off(a)
        e = elf.index(b"\0", o)
        z = e
        while z < hi and elf[z] == 0:
            z += 1
        refs = [addr(p) for p in range(lo, hi - 3, 4) if struct.unpack_from("<I", elf, p)[0] == a]
        out[a] = (elf[o:e].decode("cp932"), refs, z - o)
    return out


if __name__ == "__main__":
    sys.path.insert(0, __import__("os").path.dirname(__file__))
    from game import local_path
    elf = open(local_path("SLPS_257.43"), "rb").read()
    st = strings(elf)
    noref = [a for a in st if not st[a][1]]
    print(len(st), "strings,", len(noref), "without a pointer,", sum(len(v[0]) for v in st.values()), "chars")
    for a in sorted(st)[:: max(1, len(st) // 40)]:
        print(hex(a), len(st[a][1]), st[a][2], repr(st[a][0][:40]))
