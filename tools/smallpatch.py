#!/usr/bin/env python3
"""smallpatch.py - make a small xdelta (VCDIFF) patch that holds only what the translation really changed.

  python -X utf8 smallpatch.py make   ORIGINAL TRANSLATED PATCH     make the patch, report, and check it
  python -X utf8 smallpatch.py verify ORIGINAL TRANSLATED PATCH     only check an existing patch
  python -X utf8 smallpatch.py report TRANSLATED PATCH              which disc files the patch's new bytes are in

ORIGINAL / TRANSLATED: .iso (2048-byte sectors) or raw .bin (2352). Needs Python 3 and numpy, nothing else.
Works with xdelta3 and Delta Patcher (default code table, no secondary compression, Adler-32 per window).

Why: the older vcdiff.py / release.py matched data only at the same offset or in whole 2048-byte sectors. When a file
inside a packed archive changes size, everything after it shifts by a few bytes, nothing lines up any more, and the
patch carried the rest of the archive - hundreds of MB of the game's own data. This tool compares every changed disc
file with the original file of the same name and finds equal data at ANY byte offset.

If the xdelta3 program is found (on the PATH, or xdelta3.exe next to this file) it does the comparing: faster, and
smaller where an archive really holds new data. Otherwise the built-in search is used; the patch is just as correct.
"""
import bisect, hashlib, os, shutil, struct, subprocess, sys, tempfile, zlib
import numpy as np

WIN = 8 << 20                      # target bytes per patch window (xdelta3's own default)
MOVIES = ('.SFD', '.PSS', '.STR', '.PAM', '.PAMF', '.M2V', '.MPG', '.IPU', '.USM', '.BIK', '.AVI', '.M2TS')
P = 0x9E3779B97F4A7C15 | 1


def vint(n):
    b = [n & 127]; n >>= 7
    while n: b.append(128 | (n & 127)); n >>= 7
    return bytes(reversed(b))


def rint(b, p):
    n = 0
    while True:
        c = b[p]; p += 1; n = (n << 7) | (c & 127)
        if not c & 128: return n, p


# ---------------------------------------------------------------- disc: list of (offset, length, name)
def disc_files(path):
    f = open(path, 'rb'); h = f.read(16)
    raw = h[:12] == b'\0' + b'\xff' * 10 + b'\0'
    ss, skip = (2352, 24 if h[15] == 2 else 16) if raw else (2048, 0)
    size = os.path.getsize(path)

    def sec(l, n=1):
        o = b''
        for i in range(n): f.seek((l + i) * ss + skip); o += f.read(2048)
        return o
    r = sec(16)
    if r[1:6] != b'CD001' or raw:                       # raw discs: sector headers sit between the data, so the
        return [(0, size, '(whole image)')]             # whole image is compared as one file
    out, seen = [], set()

    def walk(l, n, pre):
        if l in seen: return
        seen.add(l); d = sec(l, (n + 2047) // 2048); p = 0
        while p < len(d):
            L = d[p]
            if L == 0: p = (p // 2048 + 1) * 2048; continue
            e, = struct.unpack_from('<I', d, p + 2); z, = struct.unpack_from('<I', d, p + 10)
            nm = d[p + 33:p + 33 + d[p + 32]]
            if nm not in (b'\0', b'\1'):
                name = pre + nm.decode('latin1').split(';')[0]
                if d[p + 25] & 2: walk(e, z, name + '/')
                else: out.append((e * 2048, z, name))
            p += L
    walk(struct.unpack_from('<I', r, 158)[0], struct.unpack_from('<I', r, 166)[0], '')
    res = []
    for a, z, m in sorted(out):                         # PS3: files over 1 GB are stored as several extents
        a_end = a + (z + 2047) // 2048 * 2048
        if res and res[-1][2] == m and res[-1][1] == a: res[-1][1] = a_end
        elif not res or a >= res[-1][1]: res.append([a, a_end, m])
    return [(a, min(b, size) - a, m) for a, b, m in res]


# ---------------------------------------------------------------- finding equal data at any offset
class Finder:
    """index of the original's 32/64-byte blocks; a block's hash is a weighted sum of its 8-byte words"""
    def __init__(self, src):
        self.bs = 32 if len(src) < (800 << 20) else 64
        self.w = np.array([pow(P, i + 1, 1 << 64) for i in range(self.bs // 8)], np.uint64)
        n = len(src) // self.bs; H = np.empty(n, np.uint64); step = 1 << 18
        for i in range(0, n, step):
            j = min(n, i + step)
            a = np.frombuffer(src[i * self.bs:j * self.bs].tobytes(), np.uint64).reshape(-1, len(self.w))
            H[i:j] = a @ self.w
        o = np.argsort(H, kind='stable'); h = H[o]; o = o.astype(np.uint32); del H
        self.h, self.o = h, o                                        # repeated blocks stand together, in disc order
        self.uq = np.ones(n, bool)                                   # blocks that occur only once are the best guides
        if n > 1: same = h[1:] == h[:-1]; self.uq[1:] &= ~same; self.uq[:-1] &= ~same
        self.sh = np.uint64(37); self.map = np.zeros(1 << 27, bool); self.map[self.h >> self.sh] = True   # quick "surely not there" test

    def hits(self, t):
        """positions in t (uint8 array) whose block of bs bytes is in the source, and their place in the index"""
        n = len(t) - self.bs + 1
        if n <= 0 or not len(self.h): return np.empty(0, np.int64), np.empty(0, np.int64)
        b = t.tobytes(); W = np.empty(len(b) - 7, np.uint64)          # the 8-byte word starting at every byte
        for a in range(8):
            m = (len(b) - a) // 8; W[a::8] = np.frombuffer(b, np.uint64, m, a)
        h = np.zeros(n, np.uint64)
        for k, w in enumerate(self.w): h += W[8 * k:8 * k + n] * w
        w = np.nonzero(self.map[h >> self.sh])[0]; h = h[w]
        k = np.searchsorted(self.h, h); k[k == len(self.h)] = 0
        ok = self.h[k] == h
        return w[ok], k[ok]

    def nearest(self, k, want):
        """of all places holding the block at index k, the one nearest to where we expect the data"""
        if k + 1 == len(self.h) or self.h[k + 1] != self.h[k]: return int(self.o[k]) * self.bs
        e = int(np.searchsorted(self.h, self.h[k], 'right')); w = max(0, want) // self.bs
        i = k + int(np.searchsorted(self.o[k:e], w))
        c = [int(self.o[j]) for j in (i - 1, i) if k <= j < e]
        return min(c, key=lambda x: abs(x - w)) * self.bs


def same_len(a, i, b, j, lim):
    n = 0; step = 256
    while n < lim:
        k = min(step, lim - n); x = a[i + n:i + n + k] != b[j + n:j + n + k]; q = int(x.argmax())
        if x[q]: return n + q
        n += k; step = min(step * 8, 1 << 20)
    return n


def match(src, tgt):
    """list of (target pos, length, source pos or None) covering tgt"""
    out = []; F = Finder(src); N, M = len(tgt), len(src); t = 0; d = 0; C = 1 << 20; cache = [-1, None, None, None]

    def next_hit(p):
        while p < N:
            c = p // C
            if cache[0] != c:
                w, s = F.hits(np.asarray(tgt[c * C:min(N, (c + 1) * C + F.bs - 1)])); cache[:] = [c, w + c * C, s, (w + c * C)[F.uq[s]] if len(s) else w]
            k = int(np.searchsorted(cache[1], p))
            if k < len(cache[1]): return int(cache[1][k]), int(cache[2][k])
            p = (c + 1) * C
        return N, None

    def guide(p):
        """the next block that occurs once in the original (within 64 KB): (start, source) of its match, if it is a long one"""
        next_hit(p); u = cache[3]; i = int(np.searchsorted(u, p)) if u is not None else 0
        if u is None or i >= len(u) or u[i] > p + 65536: return None
        h = int(u[i]); s = int(F.o[cache[2][int(np.searchsorted(cache[1], h))]]) * F.bs
        if same_len(tgt, h, src, s, min(256, N - h, M - s)) < min(256, N - h): return None
        k = min(h - p, s, 65536)                                      # how far back does it match already?
        if k: q = np.nonzero(tgt[h - k:h] != src[s - k:s])[0]; k = k - 1 - int(q[-1]) if len(q) else k
        return h - k, s - k
    lit = good = 0
    while t < N:
        if 0 <= t + d < M:
            L = same_len(tgt, t, src, t + d, min(N - t, M - t - d))
            if L >= 16 or (L and t + L == N):
                if lit < t: out.append((lit, t - lit, None))
                out.append((t, L, t + d)); t += L; lit = t
                if L >= 2048: good = d                                 # last trustworthy shift
                continue
        if N - t > 64 and (tgt[t:t + 64] == tgt[t]).all():            # blank padding: written as one short "run"
            t += 1 + same_len(tgt, t, tgt, t + 1, N - t - 1); continue
        # next place that matches again: a nearby run at the same shift, or any known block of the original
        near = N
        if 0 <= t + d < M:
            k = min(512, N - t, M - t - d)
            if k >= 32:
                q = np.concatenate([[0], np.cumsum(tgt[t:t + k] == src[t + d:t + d + k])]); g = np.nonzero(q[32:] - q[:-32] == 32)[0]
                if len(g): near = t + int(g[0])
        if near == N or same_len(tgt, near, src, near + d, min(512, N - near, M - near - d)) < 512:
            g = guide(t)
            if g and g[1] - g[0] != d: t, d = g[0], g[1] - g[0]; continue
        p = t
        for _ in range(64):
            h, s = next_hit(p)
            if s is None or h >= near: s = None; break
            s = F.nearest(s, h + good)
            L = same_len(tgt, h, src, s, min(F.bs, N - h, M - s))
            if L >= F.bs: break
            p = h + 1; s = None
        if s is not None:
            while h > lit and s > 0 and h > t and tgt[h - 1] == src[s - 1]: h -= 1; s -= 1
            t, d = h, s - h
        elif near < N: t = near
        else: t = N if h >= N else max(t + 1, p)
    if lit < N: out.append((lit, N - lit, None))
    return out


# ---------------------------------------------------------------- writing windows
def window(tgt, ops, base):
    """one VCDIFF window. ops: (pos in tgt, len, absolute source offset or None)"""
    data, inst, addr = bytearray(), bytearray(), bytearray()
    cp = [(s, s + n) for _, n, s in ops if s is not None]
    lo, hi = (min(c[0] for c in cp), max(c[1] for c in cp)) if cp else (0, 0)
    near = [0, 0, 0, 0]; nx = 0                                        # VCDIFF "near" addresses: shorter to write
    for p, n, s in ops:
        if s is not None:
            v, m = min([(s - lo, 0)] + [(s - lo - q, 2 + i) for i, q in enumerate(near) if s - lo >= q])
            inst += bytes([19 + 16 * m]) + vint(n); addr += vint(v); near[nx] = s - lo; nx = (nx + 1) & 3; continue
        a = tgt[p:p + n]; i = 0
        ch = np.nonzero(np.diff(np.frombuffer(a, np.uint8)))[0] + 1 if n > 1 else np.empty(0, int)
        ed = np.concatenate([[0], ch, [n]]); ln = np.diff(ed)
        for k in np.nonzero(ln >= 24)[0]:                              # long runs of one byte
            q, r = int(ed[k]), int(ln[k])
            if q > i: inst += b'\x01' + vint(q - i); data += a[i:q]
            inst += b'\x00' + vint(r); data += a[q:q + 1]; i = q + r
        if i < n: inst += b'\x01' + vint(n - i); data += a[i:]
    body = vint(len(tgt)) + b'\0' + vint(len(data)) + vint(len(inst)) + vint(len(addr)) + \
        zlib.adler32(tgt).to_bytes(4, 'big') + data + inst + addr
    return (b'\x05' + vint(hi - lo) + vint(lo) if cp else b'\x04') + vint(len(body)) + body


def find_xdelta3():
    here = os.path.dirname(os.path.abspath(__file__))
    return next((x for x in (os.path.join(here, 'xdelta3.exe'), shutil.which('xdelta3')) if x and os.path.isfile(x)), None)


def by_xdelta3(exe, src, tgt, base):
    """compare one pair of files with xdelta3; returns its windows, moved to the file's place on the disc"""
    with tempfile.TemporaryDirectory() as t:
        o, n, d = (os.path.join(t, x) for x in ('old', 'new', 'delta'))
        src.tofile(o); tgt.tofile(n)
        subprocess.run([exe, '-e', '-f', '-6', '-A', '-S', 'none', '-W', str(WIN), '-B', str(1 << 29 if len(src) <= 1 << 29 else 1 << 30),
                        '-s', o, n, d], check=True)
        b = open(d, 'rb').read()
    if b[:5] != b'\xd6\xc3\xc4\0\0': raise SystemExit('unexpected xdelta3 output')
    out, p = [], 5
    while p < len(b):
        q = p; wi = b[p]; p += 1
        if wi & 1: n, p = rint(b, p); at, p = rint(b, p); head = bytes([wi]) + vint(n) + vint(at + base); q = p
        else: head = b''
        n, p = rint(b, p); p += n; out.append(head + b[q:p])
    return b''.join(out)


def make(orig, new, patch):
    exe = find_xdelta3(); print('comparing with', exe or 'the built-in search (xdelta3 not found)')
    if not exe: print('NOTE: without xdelta3 the patch can come out much bigger than it needs to be (see CLAUDE.md)')
    so, sn = os.path.getsize(orig), os.path.getsize(new)
    A = np.memmap(orig, np.uint8, 'r').view(np.ndarray); B = np.memmap(new, np.uint8, 'r').view(np.ndarray)
    old = {m: (a, z) for a, z, m in disc_files(orig)}
    reg, p = [], 0
    for a, z, m in disc_files(new):
        if a > p: reg.append((p, a, None))
        reg.append((a, a + z, m)); p = a + z
    if p < sn: reg.append((p, sn, None))
    with open(patch, 'wb') as out:
        out.write(b'\xd6\xc3\xc4\0\0'); pend = []; start = 0

        def flush(end):
            nonlocal pend, start
            if end > start: out.write(window(B[start:end].tobytes(), [(q - start, n, s) for q, n, s in pend], start))
            pend = []; start = end

        def add(q, n, s):
            while n:
                k = min(n, start + WIN - q); pend.append((q, k, s)); q += k; n -= k; s = None if s is None else s + k
                if q == start + WIN: flush(q)
        for a, b, m in reg:
            s0, z0 = old.get(m, (a, max(0, min(b, so) - a))) if m else (a, max(0, min(b, so) - a))
            if z0 >= b - a:
                same = all(np.array_equal(B[x:min(b, x + WIN)], A[s0 + x - a:s0 + min(b, x + WIN) - a]) for x in range(a, b, WIN))
            else: same = False
            if same: add(a, b - a, s0); continue
            print('  comparing', m or '(area outside files)', '%.1f MB' % ((b - a) / 1e6), flush=True)
            if exe and z0: flush(a); out.write(by_xdelta3(exe, A[s0:s0 + z0], B[a:b], s0)); start = b; continue
            for q, n, s in match(A[s0:s0 + z0], B[a:b]): add(a + q, n, None if s is None else s0 + s)
            flush(a + (b - a))
        flush(sn)


# ---------------------------------------------------------------- checking and reporting
def windows(patch):
    b = np.memmap(patch, np.uint8, 'r'); hd = b[:5].tobytes()
    if hd[:4] != b'\xd6\xc3\xc4\0' or hd[4]: raise SystemExit('not a plain VCDIFF patch')
    p = 5; T = 0
    while p < len(b):
        h = b[p:p + 64].tobytes(); q = 1; so = sl = 0; wi = h[0]
        if wi & 1: sl, q = rint(h, q); so, q = rint(h, q)
        n, q = rint(h, q); w = b[p + q:p + q + n].tobytes(); p += q + n
        ts, i = rint(w, 0); i += 1; dl, i = rint(w, i); il, i = rint(w, i); al, i = rint(w, i)
        ck = None
        if wi & 4: ck = int.from_bytes(w[i:i + 4], 'big'); i += 4
        yield T, ts, so, sl, w[i:i + dl], w[i + dl:i + dl + il], w[i + dl + il:], ck
        T += ts


def code_table():
    """the standard VCDIFF instruction table: (type, size, mode) twice; types 0 run, 1 add, 2 copy, None"""
    N = (None, 0, 0); t = [((0, 0, 0), N)] + [((1, i, 0), N) for i in range(18)]
    for m in range(9): t += [((2, 0, m), N)] + [((2, i, m), N) for i in range(4, 19)]
    for m in range(6): t += [((1, a, 0), (2, c, m)) for a in range(1, 5) for c in range(4, 7)]
    for m in range(6, 9): t += [((1, a, 0), (2, 4, m)) for a in range(1, 5)]
    return t + [((2, 4, m), (1, 1, 0)) for m in range(9)]


TABLE = code_table()


def steps(ins, ad, sl):
    """the instructions of one window: (type, size, address in source segment + target)"""
    near = [0] * 4; nx = 0; same = [0] * 768; ip = ap = o = 0
    while ip < len(ins):
        pair = TABLE[ins[ip]]; ip += 1
        for ty, n, m in pair:
            if ty is None: continue
            if n == 0: n, ip = rint(ins, ip)
            a = 0
            if ty == 2:
                if m >= 6: a = same[(m - 6) * 256 + ad[ap]]; ap += 1
                else:
                    a, ap = rint(ad, ap)
                    if m == 1: a = sl + o - a
                    elif m: a += near[m - 2]
                near[nx] = a; nx = (nx + 1) & 3; same[a % 768] = a
            yield ty, n, a; o += n


def verify(orig, new, patch):
    A = np.memmap(orig, np.uint8, 'r').view(np.ndarray); h = hashlib.md5()
    for T, ts, so, sl, data, ins, ad, ck in windows(patch):
        t = bytearray(); dp = 0
        for ty, n, a in steps(ins, ad, sl):
            if ty == 1: t += data[dp:dp + n]; dp += n
            elif ty == 0: t += data[dp:dp + 1] * n; dp += 1
            elif a + n <= sl: t += A[so + a:so + a + n].tobytes()
            elif a >= sl and a - sl + n <= len(t): t += t[a - sl:a - sl + n]
            else:
                for i in range(a, a + n): t.append(int(A[so + i]) if i < sl else t[i - sl])
        if len(t) != ts or (ck is not None and zlib.adler32(bytes(t)) != ck): raise SystemExit('PATCH IS WRONG')
        h.update(t)
    g = hashlib.md5()
    with open(new, 'rb') as f:
        for d in iter(lambda: f.read(1 << 24), b''): g.update(d)
    ok = h.digest() == g.digest()
    print('rebuilds the translated image exactly:', 'YES' if ok else 'NO - DO NOT RELEASE', 'MD5', g.hexdigest())
    return ok


def report(new, patch):
    F = disc_files(new); st = [f[0] for f in F]; acc = {}
    for T, ts, so, sl, data, ins, ad, ck in windows(patch):
        o = T
        for ty, n, a in steps(ins, ad, sl):
            if ty == 1:
                i = bisect.bisect_right(st, o) - 1; m = F[i][2] if i >= 0 and o < F[i][0] + F[i][1] else '(outside files)'
                acc[m] = acc.get(m, 0) + n
            o += n
    size = os.path.getsize(patch); tot = sum(acc.values()); sz = {f[2]: f[1] for f in F}
    print('patch %.2f MB, new bytes %.2f MB, in:' % (size / 1e6, tot / 1e6))
    for m, n in sorted(acc.items(), key=lambda x: -x[1])[:15]: print('  %9.3f MB of %9.2f MB  %s' % (n / 1e6, sz.get(m, 0) / 1e6, m))
    bad = [m for m, n in acc.items() if m.upper().endswith(MOVIES) and n > 4096]
    if bad: print('WARNING: movie files have new data (a re-encoded movie?). Do not release:', ', '.join(bad[:10]))
    big = [m for m, n in acc.items() if n > 5e6 and n > 0.5 * sz.get(m, 1e18)]
    if big: print('WARNING: most of these files is in the patch - is the original data really changed?', ', '.join(big[:10]))


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('make', 'verify', 'report'): raise SystemExit(__doc__)
    if sys.argv[1] == 'report': report(*sys.argv[2:4]); sys.exit()
    if sys.argv[1] == 'make': make(*sys.argv[2:5])
    ok = verify(*sys.argv[2:5]); report(*sys.argv[3:5]); sys.exit(0 if ok else 1)
