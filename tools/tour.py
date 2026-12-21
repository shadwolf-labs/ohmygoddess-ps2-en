r"""Visit every map of the test disc in PCSX2 (invisible) and look for crashes - a test tool, nothing on the disc.

From save state 5 (the stage map) it patches the map-change request FUN_00107DE8 in memory so the next map
change loads realm R, stage S ("addiu s2/s3, zero, N" at 0x107E28 / 0x107E34), enters stage I, puts the
instructions back, then taps Circle (dialogue) for a while with screenshots. The emulator log
(captures/pcsx2/logs/emulog.txt, EE console on) is checked for "TLB Miss" (a bad pointer) and a fall back to
the PS2 menu (OSDSYS). Realms (stage table in DAT STAGES, see NOTES.md): 2 Area 1 (15), 3-5 Area 2A-2C (8 each),
6 Area 3 (18), 7 EVENT (41).

  python -X utf8 -I tools/tour.py [R:S ...]       default: every stage of realms 2-7
  -> captures/tour/R_S/*.png, captures/tour/results.tsv (map, verdict, first log problem)
Needs state 5 saved on the current test_j.iso at the stage map (save states don't survive a rebuild).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# OMG_TOUR=orig: the same tour on the untouched original disc (state 6, captures/tour_orig) for comparison
ORIG = os.environ.get("OMG_TOUR") == "orig"
OUT = os.path.join(ROOT, "captures", "tour_orig" if ORIG else "tour")
IMAGE = os.path.join(ROOT, "Aa Megami-sama (Japan).iso" if ORIG else "test_j.iso")
STATE = "6" if ORIG else "5"
LOG = os.path.join(ROOT, "captures", "pcsx2", "logs", "emulog.txt")
# two bad reads in a string routine that the ORIGINAL disc shows too after this jump (captures/o2): ignored
KNOWN = ("pc=0x20c234 addr=0x0", "pc=0x20c318 addr=0x0")
COUNTS = {2: 15, 3: 8, 4: 8, 5: 8, 6: 18, 7: 41}


def visit(r, s):
    d = os.path.join(OUT, "%d_%02d" % (r, s))
    os.makedirs(d, exist_ok=True)
    steps = ["poke:107e28:%x" % (0x24120000 | r), "poke:107e34:%x" % (0x24130000 | s),
             "press:Start", "wait:3", "press:Left", "wait:1", "press:Circle", "wait:4",
             "poke:107e28:0080902d", "poke:107e34:00a0982d", "wait:10", "shot:00"]
    for k in range(1, 13):
        steps += ["press:Circle", "wait:2.5"] + (["shot:%02d" % k] if k % 2 == 0 else [])
    steps += ["peek:218a24:8"]
    p = subprocess.run([sys.executable, "-X", "utf8", "-I", os.path.join(HERE, "run.py"), d] + steps +
                       ["--state", STATE, "--image", IMAGE],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = open(LOG, encoding="utf-8", errors="replace").read() if os.path.exists(LOG) else ""
    bad = [l for l in log.splitlines() if ("TLB Miss" in l and not any(k in l for k in KNOWN))
           or "OSDSYS" in l or "Restart." in l]
    peek = [l for l in p.stdout.splitlines() if "peek:" in l]
    where = peek[-1].split()[-8:] if peek else []
    if p.returncode != 0:
        verdict = "RUN FAILED"
    elif bad:
        verdict = "CRASH"
    else:
        verdict = "ok"
    return verdict, (bad[0] if bad else p.stderr.strip()[-200:] if p.returncode else ""), " ".join(where)


def main(argv):
    maps = [tuple(int(x) for x in a.split(":")) for a in argv] or \
           [(r, s) for r, n in COUNTS.items() for s in range(1, n + 1)]
    os.makedirs(OUT, exist_ok=True)
    res = os.path.join(OUT, "results.tsv")
    for r, s in maps:
        v, why, where = visit(r, s)
        with open(res, "a", encoding="utf-8") as f:
            f.write("%d:%d\t%s\t%s\t%s\n" % (r, s, v, where, why))
        print(r, s, v, where, why, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
