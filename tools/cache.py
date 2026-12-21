"""The file cache bundles: CACHE0.BLN (index) + CACHE1.BLN (blocks). See NOTES.md "File cache".

CACHE0: u32 1000 (slots), u32 ?, u32 ?, u32 0, then 12-byte records (block id, offset, size) into CACHE1
(unused slots are zero). A block is a chain of parts, each 16-aligned: char tag[4] ("grp." "evt." "scr."
"snd."), u32 info = the file's offset in its archive (GRP.BIN ...), u32 size, then the file exactly as stored
in the archive (PKv0). Unknown tags end the walk (the rest of the block is kept).

  blocks(c0)                    -> [(slot, id, offset, size)]
  parts(c1, off, size)          -> [(pos, tag, info, size)]
  rebuild(c0, c1, arcs_old, arcs_new) -> (new c0, new c1, replaced count): every part whose archive file
      changed (or moved) gets the new stored bytes and offset; blocks are laid out again when one grows.
  python -X utf8 -I tools/cache.py check     every part = its archive file?
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archive  # noqa: E402

TAGS = {b"grp.": "GRP", b"evt.": "EVT", b"scr.": "SCR", b"snd.": "SND", b"dat.": "DAT", b"prv.": "PRV"}
ALIGN = 0x800       # blocks start on sector boundaries in CACHE1


def blocks(c0):
    res = []
    for i in range((len(c0) - 0x10) // 12):
        k, o, z = struct.unpack_from("<3I", c0, 0x10 + 12 * i)
        if z:
            res.append((i, k, o, z))
    return res


def parts(c1, off, size):
    res, p, end = [], off, off + size
    while p + 12 <= end:
        tag, info, sz = struct.unpack_from("<4sII", c1, p)
        if tag not in TAGS:
            break
        res.append((p, tag, info, sz))
        p += 12 + sz
        p += -p % 16
    return res


def by_offset(arc_bytes):
    """{offset: (name, size)} of an archive."""
    return {off: (nm, sz) for nm, off, sz in archive.entries(arc_bytes)}


def rebuild(c0, c1, arcs_old, arcs_new):
    """arcs_old/new: {"GRP": bytes, ...} (only archives that changed need to be in arcs_new)."""
    old_idx = {k: by_offset(v) for k, v in arcs_old.items()}
    new_ent = {k: {nm: (off, sz) for nm, off, sz in archive.entries(v)} for k, v in arcs_new.items()}
    out1 = bytearray()
    out0 = bytearray(c0)
    replaced = 0
    order = sorted(blocks(c0), key=lambda r: r[2])
    pos_map = {}
    for slot, k, off, size in order:
        if (off, size) in pos_map:                       # a block shared by two index records
            no, nz = pos_map[(off, size)]
            struct.pack_into("<3I", out0, 0x10 + 12 * slot, k, no, nz)
            continue
        blk = bytearray()
        ps = parts(c1, off, size)
        last = off
        for p, tag, info, sz in ps:
            a = TAGS[tag]
            data = c1[p + 12:p + 12 + sz]
            if a in arcs_new and info in old_idx.get(a, {}):
                nm, _ = old_idx[a][info]
                noff, nsz = new_ent[a][nm]
                nd = arcs_new[a][noff:noff + nsz]
                if nd != data or noff != info:
                    replaced += 1
                info, data = noff, nd
            blk += struct.pack("<4sII", tag, info, len(data)) + data
            blk += b"\0" * (-len(blk) % 16)
            last = p + 12 + sz
            last += -last % 16
        blk += c1[last:off + size]                       # whatever follows the last known part
        new_off = len(out1)
        out1 += blk
        struct.pack_into("<3I", out0, 0x10 + 12 * slot, k, new_off, len(blk))
        pos_map[(off, size)] = (new_off, len(blk))
        out1 += b"\0" * (-len(out1) % ALIGN)
    return bytes(out0), bytes(out1), replaced


def main(argv):
    from game import local_path
    c0 = open(local_path("CACHE0.BLN"), "rb").read()
    c1 = open(local_path("CACHE1.BLN"), "rb").read()
    if argv[:1] == ["check"]:
        arcs = {a: open(local_path(a + ".BIN"), "rb").read() for a in set(TAGS.values())}
        idx = {a: by_offset(v) for a, v in arcs.items()}
        good = bad = 0
        tags = {}
        for slot, k, off, size in blocks(c0):
            for p, tag, info, sz in parts(c1, off, size):
                a = TAGS[tag]
                tags[a] = tags.get(a, 0) + 1
                e = idx[a].get(info)
                if e and e[1] == sz and arcs[a][info:info + sz] == c1[p + 12:p + 12 + sz]:
                    good += 1
                else:
                    bad += 1
                    if bad < 10:
                        print("mismatch block %x part at %x %s info %x size %x" % (k, p, tag, info, sz), e)
        print("parts", tags, "match", good, "mismatch", bad)
        # does the rebuild with no changes give the same bytes?
        n0, n1, r = rebuild(c0, c1, arcs, {})
        print("identity rebuild:", n0 == c0, n1 == c1[:len(n1)] and len(n1) <= len(c1), len(n1), len(c1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
