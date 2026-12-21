"""Text lines inside the scene scripts (SCR files and their copies in the MCB1 scene bundles).

A line is a 16-byte record: s16 speaker, s16 speaker, u32 voice, u8, u8, u16, u32 text offset (from the file
start), normally followed at once by the text. The text is Shift-JIS with the renderer's codes
(NOTES.md "Text"): it ends with a control (08 0C = wait for a button, 08 = no wait ...) and a 0 byte, padded
with anything to the next multiple of 4.

records(data) -> [Line]; apply(data, table) writes English: in place when it fits the old text's room,
otherwise in a text pool placed before the file's pointer fix-up list (the record's offset is changed; the
old room is zeroed). Keys of `table` are the Japanese text without its ending control (see Line.key).
"""
import struct
from dataclasses import dataclass

# a record's text offset points 4 bytes on, and the text starts with a printable byte or a known code
STARTS = set(range(0x20, 0x7F)) | set(range(0x81, 0xA0)) | set(range(0xA1, 0xE0)) | set(range(0xE0, 0xF0)) | {0x0A}


@dataclass
class Line:
    ptr: int        # position of the u32 text offset
    start: int      # first text byte
    end: int        # position of the 0 byte that ends the text
    room: int       # bytes available up to the next multiple of 4 after the 0
    body: bytes     # text without its ending control
    tail: bytes     # ending control (e.g. b"\\x08\\x0c"), may be empty

    @property
    def key(self):
        return self.body.decode("cp932")


def split_tail(raw):
    i = raw.rfind(b"\x08")
    # a control at the very end: 08 + one code byte (or 08 alone)
    if i != -1 and len(raw) - i <= 2:
        return raw[:i], raw[i:]
    return raw, b""


def records(data):
    res = []
    n = len(data)
    p = 12
    while p <= n - 8:
        v = struct.unpack_from("<I", data, p)[0]
        if v == p + 4 and data[p + 4] in STARTS:
            e = data.find(b"\0", p + 4)
            if e == -1:
                break
            raw = data[p + 4:e]
            try:
                raw.decode("cp932")
            except UnicodeDecodeError:
                p += 4; continue
            body, tail = split_tail(raw)
            if not body.strip(b" ") and not tail:
                # not a line: script commands that only look like one ("20 00" after a pointer to itself,
                # 1,132 places). Writing them as text broke the script (real-PS2 freeze, REVIEW_LOG 2026-12-14).
                p += 4; continue
            room = (e + 1 + 3) // 4 * 4 - (p + 4)
            res.append(Line(p, p + 4, e, room, body, tail))
            p = (e + 1 + 3) // 4 * 4
            continue
        p += 4
    return res


def encode(text):
    return text.encode("cp932")


def apply(data, table):
    """New file bytes with every line whose key is in `table` replaced. Returns (bytes, replaced, moved).
    File layout: u32 n, then n (offset, value) pairs; pair 0's offset = the pointer fix-up list at the end of
    the file (u32 count, then the position of every pointer the loader turns into an address). Lines that
    don't fit their room go to a pool inserted just before that list (pair 0's offset is moved)."""
    reloc = struct.unpack_from("<I", data, 4)[0]
    out = bytearray(data[:reloc])
    pool = bytearray()
    base = reloc
    replaced = moved = 0
    for ln in records(data):
        if ln.key not in table:
            continue
        new = encode(table[ln.key]) + ln.tail + b"\0"
        replaced += 1
        if len(new) <= ln.room:
            out[ln.start:ln.start + ln.room] = new + bytes(ln.room - len(new))
        else:
            out[ln.start:ln.start + ln.room] = bytes(ln.room)
            pos = base + len(pool)
            pool += new + bytes(-len(new) % 4)
            struct.pack_into("<I", out, ln.ptr, pos)
            moved += 1
    struct.pack_into("<I", out, 4, base + len(pool))
    return bytes(out + pool + data[reloc:]), replaced, moved
