#!/usr/bin/env python3
"""Release: make the xdelta (VCDIFF) patch from the Redump image to the translated disc, check it by applying it
to the original, and write work/release/ (patch + README.txt with checksums).

  python -X utf8 -I tools/release.py VERSION [--disc FILE.iso]      (default disc: test_j.iso)

This build MOVES files (grown archives go to the end of the disc and the
MCB1 bundles shift), so a window cannot simply use the same range of the original as its source. Each target
sector is matched to a sector of the original: first at the offset the previous sector used, else by a hash
of every original sector. A window (1 MiB of the target, split smaller when its matches are far apart) then
takes the span of the original that its matches cover as its source segment; matched sectors become COPY,
the rest ADD (bytes equal to the expected original sector for 8+ bytes in a row stay COPY). Plain RFC 3284,
default code table, xdelta3's Adler-32 per window, so xdelta3 / Delta Patcher refuse a wrong source file.
Everything is streamed (never a whole disc in RAM).
"""
import hashlib
import mmap
import os
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import game  # noqa: E402
import vcdiff  # noqa: E402
from game import ROOT  # noqa: E402

NAME = "Aa Megami-sama (Oh My Goddess!)"
FILE_NAME = "Aa.Megami-sama"
SRC_SIZE = 1372618752                               # Redump SLPS-25743, NOTES.md
SRC_MD5 = "c31ea4946dc857b1c86378df29578de0"
SRC_SHA1 = "cd80a83d6af3a4de5ac806c96511431f8634d8c0"
HDR = b"\xd6\xc3\xc4\x00\x00"                     # VCDIFF magic, no header extras
SEC = 2048
WIN_SECS = vcdiff.WIN // SEC                       # 512 sectors per window
SPAN = 8 << 20                                     # largest source segment of one window


class Sums:
    def __init__(self):
        self.n, self.crc, self.md5, self.sha1 = 0, 0, hashlib.md5(), hashlib.sha1()

    def add(self, b):
        self.n += len(b); self.crc = zlib.crc32(b, self.crc); self.md5.update(b); self.sha1.update(b)

    def __str__(self):
        return "%d bytes, CRC32 %08X, MD5 %s, SHA-1 %s" % (self.n, self.crc, self.md5.hexdigest(),
                                                            self.sha1.hexdigest())


def h8(b):
    return hashlib.blake2b(b, digest_size=8).digest()


def sector_map(src, tgt):
    """for every target sector: (matched original sector or -1, expected original sector or -1)."""
    ns, nt = len(src) // SEC, len(tgt) // SEC
    first = {}
    for i in range(ns):
        first.setdefault(h8(src[i * SEC:(i + 1) * SEC]), i)
        if i % 300000 == 0:
            print("  hashing original %d%%" % (100 * i // ns), flush=True)
    match = np.full(nt, -1, np.int64)
    ref = np.full(nt, -1, np.int64)
    off = 0
    for t in range(nt):
        sec = tgt[t * SEC:(t + 1) * SEC]
        p = t + off
        if 0 <= p < ns and src[p * SEC:(p + 1) * SEC] == sec:
            match[t] = p; continue
        if t < ns and src[t * SEC:(t + 1) * SEC] == sec:
            match[t] = t; off = 0; continue
        s = first.get(h8(sec))
        if s is not None and src[s * SEC:(s + 1) * SEC] == sec:
            match[t] = s; off = s - t; continue
        ref[t] = p if 0 <= p < ns else -1          # changed sector: compare with where it would have been
        if t % 300000 == 0:
            print("  matching %d%%" % (100 * t // nt), flush=True)
    return match, ref


def runs_equal(a, b, minrun=8):
    """(start, end) of runs of >= minrun equal bytes between two equal-length byte strings."""
    eq = np.frombuffer(a, np.uint8) == np.frombuffer(b, np.uint8)
    d = np.diff(np.concatenate(([0], eq.astype(np.int8), [0])))
    st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    keep = (en - st) >= minrun
    return list(zip(st[keep].tolist(), en[keep].tolist()))


def window(src, tgt, match, ref, t0, t1):
    """one VCDIFF window for target sectors [t0, t1)."""
    pos = [match[t] for t in range(t0, t1) if match[t] >= 0] + [ref[t] for t in range(t0, t1) if ref[t] >= 0]
    lo = min(pos) * SEC if pos else 0
    hi = (max(pos) + 1) * SEC if pos else 0
    ops = []                                       # ("C", source address in segment, size) / ("A", bytes)

    def add_copy(a, n):
        if ops and ops[-1][0] == "C" and ops[-1][1] + ops[-1][2] == a:
            ops[-1] = ("C", ops[-1][1], ops[-1][2] + n)
        else:
            ops.append(("C", a, n))

    def add_data(b):
        if ops and ops[-1][0] == "A":
            ops[-1] = ("A", ops[-1][1] + b)
        else:
            ops.append(("A", b))

    for t in range(t0, t1):
        sec = tgt[t * SEC:(t + 1) * SEC]
        if match[t] >= 0:
            add_copy(match[t] * SEC - lo, SEC); continue
        if ref[t] < 0:
            add_data(sec); continue
        r = ref[t] * SEC
        old = src[r:r + SEC]
        i = 0
        for a, b in runs_equal(old, sec):
            if a > i:
                add_data(sec[i:a])
            add_copy(r - lo + a, b - a); i = b
        if i < SEC:
            add_data(sec[i:])
    data, inst, addr = bytearray(), bytearray(), bytearray()
    for op in ops:
        if op[0] == "C":
            inst += bytes([19]) + vcdiff.vint(op[2]); addr += vcdiff.vint(op[1])
        else:
            inst += bytes([1]) + vcdiff.vint(len(op[1])); data += op[1]
    tb = tgt[t0 * SEC:t1 * SEC]
    body = vcdiff.vint(len(tb)) + b"\x00" + vcdiff.vint(len(data)) + vcdiff.vint(len(inst)) + \
        vcdiff.vint(len(addr)) + zlib.adler32(tb).to_bytes(4, "big") + data + inst + addr
    if not pos:                                    # nothing from the original: no source segment
        return bytes([0x04]) + vcdiff.vint(len(body)) + body
    return bytes([0x01 | 0x04]) + vcdiff.vint(hi - lo) + vcdiff.vint(lo) + vcdiff.vint(len(body)) + body


def spans(match, ref, t0, t1):
    """split [t0, t1) until each piece's source positions fit in SPAN."""
    pos = np.concatenate((match[t0:t1][match[t0:t1] >= 0], ref[t0:t1][ref[t0:t1] >= 0]))
    if t1 - t0 == 1 or not len(pos) or (pos.max() + 1 - pos.min()) * SEC <= SPAN:
        return [(t0, t1)]
    m = (t0 + t1) // 2
    return spans(match, ref, t0, m) + spans(match, ref, m, t1)


def main(argv):
    version = argv[0]
    disc = argv[argv.index("--disc") + 1] if "--disc" in argv else game.TEST
    out = os.path.join(ROOT, "work", "release")
    os.makedirs(out, exist_ok=True)
    assert os.path.getsize(game.ORIGINAL) == SRC_SIZE, "not the Redump image (size)"
    tsize = os.path.getsize(disc)
    assert tsize % SEC == 0
    pname = "%s.English.%s.xdelta" % (FILE_NAME, version)
    ppath = os.path.join(out, pname)
    with open(game.ORIGINAL, "rb") as fs, open(disc, "rb") as ft:
        src = mmap.mmap(fs.fileno(), 0, access=mmap.ACCESS_READ)
        tgt = mmap.mmap(ft.fileno(), 0, access=mmap.ACCESS_READ)
        ss, ts = Sums(), Sums()
        for o in range(0, SRC_SIZE, vcdiff.WIN):
            ss.add(src[o:o + vcdiff.WIN])
        assert ss.md5.hexdigest() == SRC_MD5 and ss.sha1.hexdigest() == SRC_SHA1, "not the Redump image"
        print("original (Redump SLPS-25743):", ss, flush=True)
        for o in range(0, tsize, vcdiff.WIN):
            ts.add(tgt[o:o + vcdiff.WIN])
        print("translated disc:", ts, flush=True)
        match, ref = sector_map(src, tgt)
        nt = tsize // SEC
        print("sectors: %d copied whole, %d changed" % ((match >= 0).sum(), (match < 0).sum()), flush=True)
        nwin = 0
        with open(ppath, "wb") as fp:
            fp.write(HDR)
            for w0 in range(0, nt, WIN_SECS):
                for a, b in spans(match, ref, w0, min(nt, w0 + WIN_SECS)):
                    fp.write(window(src, tgt, match, ref, a, b)); nwin += 1
        print("patch %s: %.2f MB, %d windows" % (pname, os.path.getsize(ppath) / 1e6, nwin), flush=True)
        # check: apply the patch to the original, window by window, and compare with the disc
        patch = open(ppath, "rb").read()
        assert patch[:5] == HDR
        p, k, tp = 5, Sums(), 0
        while p < len(patch):
            q, ssz, spos = p + 1, 0, 0
            if patch[p] & 1:
                ssz, q = vcdiff.rint(patch, q); spos, q = vcdiff.rint(patch, q)
            enc, q = vcdiff.rint(patch, q)
            end = q + enc
            t = vcdiff.apply(SegSource(spos, src[spos:spos + ssz]), HDR + patch[p:end])
            assert t == tgt[tp:tp + len(t)], "patch does not reproduce the disc at %d" % tp
            k.add(t); tp += len(t); p = end
        assert tp == tsize and k.md5.hexdigest() == ts.md5.hexdigest()
        print("patch applied to the Redump image gives the translated disc:", k)
    open(os.path.join(out, "README.txt"), "w", encoding="utf-8", newline="\r\n").write(
        "%s (PS2) - English translation %s by shadwolf-labs\n"
        "(original title: Aa Megami-sama, Marvelous Interactive 2007, SLPS-25743)\n"
        "\n"
        "Apply \"%s\" with Delta Patcher or another xdelta patcher to the Redump image\n"
        "(Redump \"Aa Megami-sama (Japan)\", SLPS-25743; the reprint SLPS-25894 is the same image):\n"
        "  %s\n"
        "  %s\n\n"
        "Patched image (fits a single-layer DVD):\n  %s\n"
        % (NAME, version, pname, game.ISO_NAME, ss, k))
    print("->", out)
    return 0


class SegSource:
    """a stand-in for the whole original: only [spos, spos+len(seg)) is real (all a window may read)."""
    def __init__(self, spos, seg):
        self.spos, self.seg = spos, seg

    def __getitem__(self, sl):
        assert sl.start == self.spos
        return self.seg[:sl.stop - sl.start]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
