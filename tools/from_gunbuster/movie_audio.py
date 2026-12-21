r"""Sound of every movie (MOVIE0-2\*.PSS on the original disc, read-only) as WAV in work/audio/movies
(48 kHz stereo 16-bit, as stored). Prints each movie's length.

  python -X utf8 -I tools/movie_audio.py [NAME ...]
"""
import os
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ps2"))
sys.path.insert(0, HERE)
import pss  # noqa: E402
import ps2disc  # noqa: E402
from game import ORIGINAL, ROOT  # noqa: E402

OUT = os.path.join(ROOT, "work", "audio", "movies")


def movies(only=None):
    with ps2disc.DiscImage(ORIGINAL) as disc:
        for e in disc.walk():
            name = e.path.replace("\\", "/").split("/")[-1].split(";")[0]
            if not name.upper().endswith(".PSS"):
                continue
            stem = name[:-4]
            if only and stem not in only:
                continue
            yield stem, disc.read(e)


def main(argv):
    os.makedirs(OUT, exist_ok=True)
    for name, data in movies(set(argv) or None):
        video, sound, n = pss.split(data)
        info, pos = pss.parse_sound_header(sound)
        if info["type"] != 1:
            print(name, "sound type", info["type"], "(not PCM) skipped")
            continue
        pcm = pss.deinterleave_pcm16(sound[pos:pos + info["data_size"]], info["channels"], info["interleave"])
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(info["channels"])
            w.setsampwidth(2)
            w.setframerate(info["rate"])
            w.writeframes(pcm.tobytes())
        print("%-8s %6.1f s" % (name, len(pcm) / info["channels"] / info["rate"]))


if __name__ == "__main__":
    main(sys.argv[1:])
