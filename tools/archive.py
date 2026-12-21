"""The game's .BIN archives (DAT, SCR, EVT, PRV, GRP, SND, VOICE VCE1J). See NOTES.md "Archives".

Header: u32 table size in bytes (20 per entry), then entries: char name[12] (zero padded), u32 size,
u32 offset (from the archive start). Files start on 0x800 boundaries. The last entry is blank (name "", 0, 0).
Files are stored PKv0-packed (tools/pk.py), except VCE1J (raw sounds) and SND.

  entries(data)                      -> [(name, offset, size)] (blank last entry left out)
  replace(data, {name: bytes})       -> new archive; new data must be in stored form (packed already).
      Each file stays in its slot when it fits (the sectors up to the next file); otherwise the archive is
      laid out again (later files move up, their entries are rewritten).
  python -X utf8 -I tools/archive.py list ARCHIVE
"""
import struct
import sys

SECTOR = 0x800


def entries(data):
    tsize = struct.unpack_from("<I", data, 0)[0]
    res = []
    for i in range(tsize // 20):
        nm, sz, off = struct.unpack_from("<12sII", data, 4 + 20 * i)
        nm = nm.rstrip(b"\0").decode("latin-1")
        if not nm and not sz and not off:
            continue
        res.append((nm, off, sz))
    return res


def get(data, name):
    for nm, off, sz in entries(data):
        if nm == name:
            return data[off:off + sz]
    raise KeyError(name)


def replace(data, files):
    """files: {name: stored bytes}. Returns (new archive bytes, {name: (old offset, new offset)} moved)."""
    ents = entries(data)
    names = [e[0] for e in ents]
    for k in files:
        if k not in names:
            raise KeyError(k)
    order = sorted(range(len(ents)), key=lambda i: ents[i][1])     # by position in the archive
    ends = {}
    for a, b in zip(order, order[1:] + [None]):
        ends[a] = ents[b][1] if b is not None else len(data)
    blobs = [files.get(nm, data[off:off + sz]) for nm, off, sz in ents]
    fits = all(ents[i][1] + len(blobs[i]) <= ends[i] for i in range(len(ents)) if ents[i][0] in files)
    moved = {}
    if fits:
        out = bytearray(data)
        for i, (nm, off, sz) in enumerate(ents):
            if nm in files:
                b = blobs[i]
                out[off:ends[i]] = b + b"\0" * (ends[i] - off - len(b))
                struct.pack_into("<I", out, 4 + 20 * i + 12, len(b))
        return bytes(out), moved
    first = min(e[1] for e in ents)
    out = bytearray(data[:first])
    for i in order:
        nm, off, sz = ents[i]
        b = blobs[i]
        new = len(out)
        out += b + b"\0" * (-len(b) % SECTOR)
        struct.pack_into("<II", out, 4 + 20 * i + 12, len(b), new)
        if new != off:
            moved[nm] = (off, new)
    return bytes(out), moved


def main(argv):
    if len(argv) == 2 and argv[0] == "list":
        data = open(argv[1], "rb").read()
        for nm, off, sz in entries(data):
            print("%-12s %10x %9d %s" % (nm, off, sz, data[off:off + 4]))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
