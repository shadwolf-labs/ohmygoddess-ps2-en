r"""Voice clips with no text line -> WAV for Whisper.

DBGM1/VCE1J.BIN: archive (tools/archive.py), files stored as is: "SHDLIB VOICE2", u32 data size at 0x10,
u32 rate at 0x14 (32000), PS2 ADPCM mono from 0x80. Text lines name their clip (EVT *M message records).

  python -X utf8 -I tools/voice_extract.py     -> work/audio/voices/NAME.wav, work/audio/voices/list.json
"""
import json
import os
import re
import struct
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archive  # noqa: E402
import pk  # noqa: E402
import vag  # noqa: E402
from game import ROOT, local_path  # noqa: E402

OUT = os.path.join(ROOT, "work", "audio", "voices")


def with_text():
    """Clips named by a message record (EVT *M files: "M" + id, then the voice name, then the text). Not
    ids.json's ctx: it names only the first of identical lines."""
    have = set()
    evt = open(local_path("EVT.BIN"), "rb").read()
    for name, off, size in archive.entries(evt):
        if name.endswith("M"):
            b = pk.decompress(evt[off:off + size]) if evt[off:off + 4] == b"PKv0" else evt[off:off + size]
            have.update(m.group(1).decode() for m in re.finditer(rb"M[A-Z0-9]{6,10}\0+([A-Z0-9_]{1,10})\0+\|", b))
    return have


def main():
    os.makedirs(OUT, exist_ok=True)
    d = open(local_path("DBGM1/VCE1J.BIN"), "rb").read()
    have = with_text()
    lst = {}
    for name, off, size in archive.entries(d):
        if name in have:
            continue
        b = d[off:off + size]
        assert b[:13] == b"SHDLIB VOICE2", name
        n, rate = struct.unpack_from("<II", b, 0x10)
        pcm = vag.decode(b[0x80:0x80 + n])
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        lst[name] = round(len(pcm) / rate, 2)
    json.dump(lst, open(os.path.join(OUT, "list.json"), "w"), indent=0)
    print(len(lst), "clips,", round(sum(lst.values()) / 60, 1), "min ->", OUT)


if __name__ == "__main__":
    main()
