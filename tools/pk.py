"""The game's compression "PKv0" (program FUN_001bc0e0, dispatch FUN_001bbed0; see NOTES.md "Compression").

File: "PKv0", u32 unpacked size, then a command stream. Each command byte c is classed by its number of
leading 1 bits n:
  n=0  0vvvvvvv vvvvvvvv   copy: v = 15 bits, distance (v >> 3) + 1, length (v & 7) + 3
  n=1  10kkkkkk            k more bytes (c == 0x80: END). From the copy source if the last command was a
                           copy (the source pointer runs on), else literal bytes from the stream.
  n=2  110vvvvv            short copy: distance (v >> 2) + 1 (1-8), length (v & 3) + 2 (2-5)
  n=3  1110kkkk            k + 1 literal bytes (1-16); ends "copy mode"
  n=4..8                   long runs like n=1: ((c&15)+1)<<6, ((c&7)+1)<<10, ((c&3)+1)<<13, 0x8000, 0x10000
The variants PKv1-PKv3 (other decoders at 0x1bc3d0, 0x1bc6c0, 0x1bc9c0) were not seen on the disc.

  python -X utf8 -I tools/pk.py test FILE...      round-trip check (decode -> encode -> decode)
"""
import struct
import sys

MAGIC = b"PKv0"


def is_packed(b, pos=0):
    return b[pos:pos + 4] == MAGIC


def unpacked_size(b, pos=0):
    return struct.unpack_from("<I", b, pos + 4)[0]


def decompress(b, pos=0):
    """Unpack the PKv0 data at b[pos:]. Returns the unpacked bytes."""
    if b[pos:pos + 4] != MAGIC:
        raise ValueError("not PKv0 data")
    want = struct.unpack_from("<I", b, pos + 4)[0]
    s = pos + 8
    out = bytearray()
    ref = None                      # copy source that runs on (None = literal mode)
    while True:
        c = b[s]
        if c == 0x80:
            break
        n = 0
        m = 0x80
        while n < 8 and c & m:
            n += 1
            m >>= 1
        if n == 0:
            v = (c << 8) | b[s + 1]
            s += 2
            p = len(out) - (v >> 3) - 1
            for _ in range((v & 7) + 3):
                out.append(out[p])
                p += 1
            ref = p
        elif n == 2:
            s += 1
            v = c & 0x3F
            p = len(out) - (v >> 2) - 1
            for _ in range((v & 3) + 2):
                out.append(out[p])
                p += 1
            ref = p
        elif n == 3:
            s += 1
            k = (c & 0x1F) + 1
            out += b[s:s + k]
            s += k
            ref = None
        else:
            s += 1
            k = {1: c & 0x3F, 4: ((c & 0x0F) + 1) << 6, 5: ((c & 7) + 1) << 10,
                 6: ((c & 3) + 1) << 13, 7: 0x8000, 8: 0x10000}[n]
            if ref is None:
                out += b[s:s + k]
                s += k
            else:
                for _ in range(k):
                    out.append(out[ref])
                    ref += 1
    if len(out) != want:
        raise ValueError("PKv0: unpacked %d bytes, header says %d" % (len(out), want))
    return bytes(out)


def compress(data, chain=64):
    """Pack data as PKv0 (greedy LZ, hash chains). Output decodes with the game's routine."""
    data = bytes(data)
    n = len(data)
    out = bytearray(MAGIC + struct.pack("<I", n))
    head = {}
    prev = [0] * n
    lit = bytearray()
    copy_mode = False

    def flush_lits():
        nonlocal copy_mode
        i = 0
        first = True
        while i < len(lit):
            if first:                      # 1110kkkk: leave copy mode, up to 16 bytes
                k = min(16, len(lit) - i)
                out.append(0xE0 | (k - 1))
                first = False
            else:                          # 10kkkkkk in literal mode: up to 63 bytes
                k = min(63, len(lit) - i)
                out.append(0x80 | k)
            out.extend(lit[i:i + k])
            i += k
        lit.clear()
        if i:
            copy_mode = False

    def insert(i):
        if i + 3 <= n:
            h = data[i:i + 3]
            prev[i] = head.get(h, -1)
            head[h] = i

    i = 0
    while i < n:
        best_len, best_dist = 0, 0
        if i + 2 <= n:
            # short copies (distance 1-8, length 2+) and long ones through the hash chain
            for d in range(1, min(8, i) + 1):
                L = 0
                while i + L < n and data[i + L] == data[i - d + L] and L < 4096:
                    L += 1
                if L > best_len:
                    best_len, best_dist = L, d
            if i + 3 <= n:
                j = head.get(data[i:i + 3], -1)
                tries = chain
                while j >= 0 and tries and i - j <= 4096:
                    d = i - j
                    if data[j + best_len:j + best_len + 1] == data[i + best_len:i + best_len + 1] or best_len == 0:
                        L = 0
                        while i + L < n and data[j + L] == data[i + L] and L < 4096:
                            L += 1
                        if L > best_len:
                            best_len, best_dist = L, d
                    j = prev[j]
                    tries -= 1
        ok = (best_len >= 3) or (best_len == 2 and best_dist <= 8)
        if not ok:
            lit.append(data[i])
            insert(i)
            i += 1
            continue
        flush_lits()
        L, d = best_len, best_dist
        if d <= 8:
            first = min(L, 5)
            out.append(0xC0 | ((d - 1) << 2) | (first - 2))
        else:
            first = min(L, 10)
            v = ((d - 1) << 3) | (first - 3)
            out += bytes([v >> 8, v & 0xFF])
        copy_mode = True
        rest = L - first
        while rest > 0:                    # 10kkkkkk: the copy runs on
            k = min(63, rest)
            out.append(0x80 | k)
            rest -= k
        for t in range(i, i + L):
            insert(t)
        i += L
    flush_lits()
    out.append(0x80)
    return bytes(out)


def main(argv):
    if argv[:1] == ["test"]:
        import os
        bad = 0
        for p in argv[1:]:
            raw = open(p, "rb").read()
            if is_packed(raw):
                raw = decompress(raw)
            c = compress(raw)
            ok = decompress(c) == raw
            bad += not ok
            print("%s %s %d -> %d" % ("ok " if ok else "BAD", os.path.basename(p), len(raw), len(c)))
        print("bad", bad)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
