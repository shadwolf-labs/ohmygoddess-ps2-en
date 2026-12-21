r"""Voice clips that no script line points to (battle shouts, menu voices ...) -> WAV for Whisper.

VOICE\VCE{k}J.BIN holds file ids 13000 + 2000k + i (archive header as the .BIN archives, files uncompressed).
Even entries are sounds ("SHDLIB VOICE2": u32 data size at 0x10, u32 rate at 0x14 (32000), PS2 ADPCM mono
from 0x80); odd entries are 16-32 byte lip-sync data. Script lines name the odd id (voice13001 = sound 13000).

  python -X utf8 -I tools/voice_extract.py [all]   -> work/audio/voices/<id>.wav, work/audio/voices/list.json
"""
import glob
import json
import os
import re
import struct
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import ps2disc  # noqa: E402
import vag  # noqa: E402
from game import ORIGINAL, ROOT  # noqa: E402

OUT = os.path.join(ROOT, "work", "audio", "voices")


def referenced():
    ref = set()
    for f in glob.glob(os.path.join(ROOT, "script", "batches", "*.tsv")):
        for m in re.finditer(r"voice(\d+)", open(f, encoding="utf-8").read()):
            ref.add(int(m.group(1)))
    return ref


def main(argv):
    every = argv[:1] == ["all"]
    ref = referenced()
    os.makedirs(OUT, exist_ok=True)
    listing = {}
    with ps2disc.DiscImage(ORIGINAL) as d:
        for e in d.walk():
            m = re.match(r"/VOICE/VCE(\d+)J\.BIN$", e.path.upper())
            if not m:
                continue
            k = int(m.group(1))
            head = d.read(e, 0, 0x800)
            n, _, unit = struct.unpack_from("<3I", head, 0)
            head = d.read(e, 0, 0x14 + 4 * n)
            for i, w in enumerate(struct.unpack_from("<%dI" % n, head, 0x14)):
                vid = 13000 + 2000 * k + i
                size = (w & 0x1FFFF) * unit
                if size <= 0x80 or (not every and (vid in ref or vid + 1 in ref)):
                    continue
                b = d.read(e, (w >> 17) * 0x800, size)
                if b[:13] != b"SHDLIB VOICE2":
                    continue
                dsize, rate = struct.unpack_from("<2I", b, 0x10)
                pcm = vag.decode(b[0x80:0x80 + dsize])
                with wave.open(os.path.join(OUT, "%d.wav" % vid), "wb") as wv:
                    wv.setnchannels(1)
                    wv.setsampwidth(2)
                    wv.setframerate(rate)
                    wv.writeframes(pcm.tobytes())
                listing[vid] = round(len(pcm) / rate, 2)
    json.dump(listing, open(os.path.join(OUT, "list.json"), "w"), indent=0)
    print("%d clips, %.0f s in all -> %s" % (len(listing), sum(listing.values()), OUT))


if __name__ == "__main__":
    main(sys.argv[1:])
