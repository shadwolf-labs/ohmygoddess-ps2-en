"""Put edited files back into one of the game's .BIN archives (format: NOTES.md "Archives").

replace(archive_bytes, {index: unpacked_bytes}) -> new archive bytes
Each file is compressed (tools/lz.py) and written into its own slot (the sectors up to the next file).
If it doesn't fit, the archive is laid out again: every later file moves up and its entry is rewritten
(the archive grows; the disc builder then moves the archive if it must).
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lz  # noqa: E402


class Packed(bytes):
    """A file already in its stored form (e.g. WL01 pictures): written as is, not compressed."""


def replace(data, files):
    n, sector, unit, shift, mask = struct.unpack_from("<5I", data, 0)
    ents = lz.archive_entries(data)
    ends = [ents[i + 1][0] if i + 1 < n else len(data) for i in range(n)]
    blobs = {}
    for i in range(n):
        off, size = ents[i]
        if i in files:
            c = files[i] if isinstance(files[i], Packed) else lz.compress(files[i])
            blobs[i] = c + b"\0" * (-len(c) % unit)
        else:
            blobs[i] = data[off:off + size]
    fits = all(len(blobs[i]) <= ends[i] - ents[i][0] for i in files)
    out = bytearray(data) if fits else bytearray(data[:ents[0][0]])
    for i in range(n):
        b = blobs[i]
        if fits:
            off = ents[i][0]
            if i in files:
                out[off:ends[i]] = b + b"\0" * (ends[i] - off - len(b))
        else:
            off = len(out)
            out += b + b"\0" * (-len(b) % sector)
        w = ((off // sector) << shift) | (len(b) // unit)
        assert len(b) // unit <= mask and off % sector == 0
        struct.pack_into("<I", out, 0x14 + 4 * i, w)
    return bytes(out)
