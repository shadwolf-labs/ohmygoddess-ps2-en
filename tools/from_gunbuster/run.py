#!/usr/bin/env python3
"""
Scripted, invisible PCSX2 runs (the private copy in captures/pcsx2, hidden desktop).

  python -X utf8 -I tools/run.py OUTDIR STEP [STEP ...] [--image ISO] [--state SLOT]

Steps (run in order):
  wait:S            wait S seconds (real time)
  press:B[+B..]     tap pad buttons together (names in tools/ps2/pcsx2_setup.KEYS: Start, Cross,
                    Circle, Up ...); press:Cross*5 = five taps
  hold:B:S          hold a button for S seconds
  shot:NAME         screenshot of PCSX2's window only -> OUTDIR/NAME.png
  every:S:N:NAME    N screenshots S seconds apart (NAME_00.png ...)
  save:SLOT         save state (captures/pcsx2/sstates, uncompressed ZIP)
  load:SLOT         load state
  dump:NAME         copy the whole 32 MB EE memory -> OUTDIR/NAME.ee (through PINE)
  peek:ADDR:LEN     print memory (hex)
  poke:ADDR:VAL     write a 32-bit word
  ff:on / ff:off    fast-forward (unlimited speed) on/off
  watch:ADDR:S:NAME for S seconds, whenever the 32-bit word at ADDR changes to a new non-zero value,
                    print it (and the word after it) and take a screenshot 0.6 s later (NAME_NNN.png);
                    e.g. watch:5f8ee8:120:v = each voice clip started (its sector, then its file)
  voices:S:NAME[:B] for S seconds log every voice clip the game loads (its id, slot) with a
                    screenshot (NAME_NNN.png); optional button B tapped every 3 s meanwhile
--state SLOT loads a save state first. Default image: the original disc (opened read-only).
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ps2"))
import pcsx2_ctl  # noqa: E402

ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from game import ORIGINAL
EE_SIZE = 32 * 1024 * 1024


def dump_ee(p, path):
    words = p.pine.read32_many(list(range(0, EE_SIZE, 4)))
    import struct
    with open(path, "wb") as f:
        f.write(struct.pack("<%dI" % len(words), *words))


def run(out, steps, image=ORIGINAL, state=None):
    os.makedirs(out, exist_ok=True)
    p = pcsx2_ctl.Pcsx2(image)
    t0 = time.time()
    watched = {}
    try:
        p.wait_ready()
        if state is not None:
            p.load_state(int(state))
        for st in steps:
            kind, _, arg = st.partition(":")
            stamp = f"[{time.time() - t0:6.1f}s] {st}"
            if kind == "wait":
                time.sleep(float(arg))
            elif kind == "press":
                b, _, n = arg.partition("*")
                for _ in range(int(n or 1)):
                    p.press(*b.split("+"))
            elif kind == "hold":
                b, s = arg.split(":")
                p.press(*b.split("+"), hold=float(s))
            elif kind == "shot":
                p.shot(os.path.join(out, arg + ".png"))
            elif kind == "every":
                s, n, name = arg.split(":")
                for i in range(int(n)):
                    p.shot(os.path.join(out, f"{name}_{i:02d}.png"))
                    time.sleep(float(s))
            elif kind == "save":
                p.save_state(int(arg))
            elif kind == "load":
                p.load_state(int(arg))
            elif kind == "dump":
                dump_ee(p, os.path.join(out, arg + ".ee"))
            elif kind == "peek":
                a, n = arg.split(":")
                a, n = int(a, 16), int(n, 0)
                print(stamp, p.pine.read_block(a, n).hex(" "))
                continue
            elif kind == "poke":
                a, v = arg.split(":")
                p.pine.write32(int(a, 16), int(v, 16))
            elif kind == "watch":
                a, s, name = arg.split(":")
                a, end = int(a, 16), time.time() + float(s)
                last, n = watched.get((a, name), (None, 0))   # carries over between watch steps
                while time.time() < end:
                    v, f = p.pine.read32(a), p.pine.read32(a + 4)
                    if v != last and v:
                        time.sleep(0.6)
                        p.shot(os.path.join(out, f"{name}_{n:03d}.png"))
                        print(f"[{time.time() - t0:6.1f}s] {name}_{n:03d} value {v:#x} next {f:#x}", flush=True)
                        n += 1
                    last = v
                    time.sleep(0.05)
                watched[(a, name)] = (last, n)
            elif kind == "voices":
                # voice loader FUN_0020f648(id, slot): last id at $29EEFC, its slot at $29EF00 (fixed addresses,
                # not heap). Game ids are 1-based: id 13001 = our voice file 13000 (work/audio/voices).
                a = arg.split(":")
                s, name = float(a[0]), a[1]
                tap = a[2] if len(a) > 2 else None
                end, nt = time.time() + s, 0
                last, n = watched.get(("v", name), 0), watched.get(("vn", name), 0)
                while time.time() < end:
                    vid, slot = p.pine.read32(0x29EEFC), p.pine.read32(0x29EF00)
                    if vid != last and 0 < vid < 50000:
                        time.sleep(0.4)
                        p.shot(os.path.join(out, f"{name}_{n:03d}.png"))
                        print(f"[{time.time() - t0:6.1f}s] {name}_{n:03d} voice {vid} (file {vid - 1}) slot {slot}",
                              flush=True)
                        n += 1
                    last = vid
                    if tap and time.time() > nt:
                        p.press(*tap.split("+"))
                        nt = time.time() + 3
                    time.sleep(0.05)
                watched[("v", name)], watched[("vn", name)] = last, n
            elif kind == "ff":
                p.key("O")
            else:
                raise SystemExit("unknown step " + st)
            print(stamp, flush=True)
    finally:
        p.stop()


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    image, state = ORIGINAL, None
    if "--image" in argv:
        i = argv.index("--image"); image = argv[i + 1]; del argv[i:i + 2]
    if "--state" in argv:
        i = argv.index("--state"); state = argv[i + 1]; del argv[i:i + 2]
    run(argv[0], argv[1:], image, state)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
