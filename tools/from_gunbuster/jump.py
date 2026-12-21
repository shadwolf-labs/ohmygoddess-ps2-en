"""Test-only scene jump (emulator memory, the disc is not changed): python tools/jump.py MAP EVENT prints run.py
poke steps; put them before New Game, e.g.
  S=$(python -X utf8 -I tools/jump.py 17 200); python tools/run.py captures/x --image test_j.iso wait:14
    press:Start wait:3 press:Start wait:4 press:Start wait:4 press:Start wait:4 $S hold:Circle:0.5 wait:4
    press:Start wait:28 ...
Code at 0x2FA980 (unused gap before our block) is entered from FUN_00104bd0 (go to map/event) and swaps the
first scene after the opening (map 28 event 10). Maps/events: NOTES.md "Scene jumps".

Prints run.py poke steps that make the game's go-to-scene routine (FUN_00104bd0) replace
"map 28 event 10" (the first scene after the opening) by MAP EVENT. Test only (emulator memory)."""
import sys
m, e = int(sys.argv[1]), int(sys.argv[2])
cave = [0x2408001c, 0x14880005, 0x2408000a, 0x14a80003, 0, 0x24040000 | m, 0x24050000 | e,
        0x27bdfff0, 0x3c0f002a, 0x080412f6, 0]
steps = ["poke:%x:%08x" % (0x2FA980 + 4 * i, w) for i, w in enumerate(cave)]
steps += ["poke:104bd4:00000000", "poke:104bd0:080bea60"]
print(" ".join(steps))
