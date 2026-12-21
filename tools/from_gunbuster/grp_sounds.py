"""GRP files stored raw that are "SHDLIB VOICE2" sounds (GRP 90-624, between the attack-name strips):
write them as WAV to work/audio/grp/<file>.wav plus list.json (seconds)."""
import json
import os
import struct
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "ps2"))
import lz  # noqa: E402
import vag  # noqa: E402
from game import ROOT  # noqa: E402

OUT = os.path.join(ROOT, "work", "audio", "grp")


def main():
    os.makedirs(OUT, exist_ok=True)
    d = open(os.path.join(ROOT, "work", "disc", "GRP.BIN"), "rb").read()
    listing = {}
    for n, (off, size) in enumerate(lz.archive_entries(d)):
        raw = d[off:off + size]
        if not raw.startswith(b"SHDLIB VOICE2"):
            continue
        dsize, rate = struct.unpack_from("<2I", raw, 0x10)
        pcm = vag.decode(raw[0x80:0x80 + dsize])
        with wave.open(os.path.join(OUT, "%04d.wav" % n), "wb") as wv:
            wv.setnchannels(1)
            wv.setsampwidth(2)
            wv.setframerate(rate)
            wv.writeframes(pcm.tobytes())
        listing[n] = round(len(pcm) / rate, 2)
    json.dump(listing, open(os.path.join(OUT, "list.json"), "w"), indent=0)
    print("%d sounds, %.0f s -> %s" % (len(listing), sum(listing.values()), OUT))


if __name__ == "__main__":
    main()
