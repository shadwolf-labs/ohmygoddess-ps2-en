"""The game's compression (program FUN_001f2750, see NOTES.md "Compression").

Control byte c, then:
  0x00                 end
  0x00-0x3F (not 0)    literal run: n = c & 0x1F (+ next byte as low 8 bits if c & 0x20); copy n bytes
  0x40-0x7F            repeat: n = (c & 0x0F) (+ next byte if c & 0x10), + 4; then one byte, written n times
  0x80-0xFF            copy: n = (c >> 5) | 4 (4..7), distance = (c & 0x1F) << 8 | next byte;
                       then any following bytes 0x60-0x7F each copy c & 0x1F more from the same place
"""
import struct


def decompress(src, pos=0):
    out = bytearray()
    c = src[pos]
    while c:
        pos += 1
        if c & 0x80:
            dist = ((c & 0x1F) << 8) | src[pos]; pos += 1
            p = len(out) - dist
            for _ in range((c >> 5) | 4):
                out.append(out[p]); p += 1
            c = src[pos]
            while c & 0xE0 == 0x60:
                pos += 1
                for _ in range(c & 0x1F):
                    out.append(out[p]); p += 1
                c = src[pos]
        elif c & 0x40:
            n = c & 0x0F
            if c & 0x10:
                n = (n << 8) | src[pos]; pos += 1
            b = src[pos]; pos += 1
            out += bytes([b]) * (n + 4)
            c = src[pos]
        else:
            n = c & 0x1F
            if c & 0x20:
                n = (n << 8) | src[pos]; pos += 1
            out += src[pos:pos + n]; pos += n
            c = src[pos]
    return bytes(out), pos + 1


def compress(data):
    """Greedy encoder for the format above (decompress(compress(x)) == x)."""
    n = len(data)
    out = bytearray()
    lit = bytearray()
    heads = {}  # 4-byte key -> recent positions

    def flush():
        p = 0
        while p < len(lit):
            k = min(len(lit) - p, 0x1FFF)
            if k < 0x20:
                out.append(k)
            else:
                out.extend((0x20 | (k >> 8), k & 0xFF))
            out.extend(lit[p:p + k]); p += k
        lit.clear()

    def add(pos):
        if pos + 4 <= n:
            heads.setdefault(data[pos:pos + 4], []).append(pos)

    i = 0
    while i < n:
        # run of one byte
        r = 1
        while i + r < n and data[i + r] == data[i] and r < 0xFFF + 4:
            r += 1
        best_len, best_d = 0, 0
        for p in reversed(heads.get(data[i:i + 4], [])[-64:]):
            d = i - p
            if d > 0x1FFF:
                break
            ln = 0
            while i + ln < n and data[p + ln] == data[i + ln] and ln < 7 + 31 * 64:
                ln += 1
            if ln > best_len:
                best_len, best_d = ln, d
        if r >= 4 and r >= best_len:
            flush()
            k = r - 4
            if k < 0x10:
                out += bytes((0x40 | k, data[i]))
            else:
                out += bytes((0x50 | (k >> 8), k & 0xFF, data[i]))
            for q in range(i, i + r):
                add(q)
            i += r
        elif best_len >= 4:
            flush()
            first = min(best_len, 7)
            out += bytes((0x80 | ((first & 3) << 5) | (best_d >> 8), best_d & 0xFF))
            rest = best_len - first
            while rest > 0:
                k = min(rest, 31)
                out.append(0x60 | k); rest -= k
            for q in range(i, i + best_len):
                add(q)
            i += best_len
        else:
            lit.append(data[i]); add(i); i += 1
    flush()
    out.append(0)
    return bytes(out)


def archive_entries(data):
    """(offset, size) of every file in one of the game's .BIN archives (FUN_00110788)."""
    n, sector, unit, shift, mask = struct.unpack_from("<5I", data, 0)
    res = []
    for i in range(n):
        w = struct.unpack_from("<I", data, 0x14 + 4 * i)[0]
        res.append(((w >> shift) * sector, (w & mask) * unit))
    return res


if __name__ == "__main__":
    import sys
    d = open(sys.argv[1], "rb").read()
    i = int(sys.argv[2])
    off, size = archive_entries(d)[i]
    out, end = decompress(d, off)
    print("entry %d: packed %d (used %d) -> %d bytes" % (i, size, end - off, len(out)))
    if len(sys.argv) > 3:
        open(sys.argv[3], "wb").write(out)
