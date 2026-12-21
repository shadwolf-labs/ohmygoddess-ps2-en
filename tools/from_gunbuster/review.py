r"""Play the test disc for a review: our private PCSX2 copy (captures\pcsx2) in a normal window, with sound and
a game controller (SDL: Xbox / PlayStation / most USB pads; the keyboard keeps working too).

The copy's settings are made for invisible automation (muted, keyboard only). This tool keeps them in
inis\PCSX2.automation.ini, writes the review settings, starts the game, waits until the emulator is closed,
then puts the automation settings back. Don't run tools/run.py while a review is open.

  python -X utf8 -I tools/review.py            -> test_j.iso from the start
  python -X utf8 -I tools/review.py MAP EVENT  -> straight to a scene (tools/jump.py; test only)
"""
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EMU = os.path.join(ROOT, "captures", "pcsx2")
INI = os.path.join(EMU, "inis", "PCSX2.ini")
KEEP = os.path.join(EMU, "inis", "PCSX2.automation.ini")
DISC = os.path.join(ROOT, "test_j.iso")

# PS2 button -> SDL controller input (PCSX2 names); added next to the keyboard keys
PAD = {"Up": "DPadUp", "Down": "DPadDown", "Left": "DPadLeft", "Right": "DPadRight",
       "Cross": "FaceSouth", "Circle": "FaceEast", "Square": "FaceWest", "Triangle": "FaceNorth",
       "Start": "Start", "Select": "Back", "L1": "LeftShoulder", "R1": "RightShoulder",
       "L2": "+LeftTrigger", "R2": "+RightTrigger", "L3": "LeftStick", "R3": "RightStick",
       "LUp": "-LeftY", "LDown": "+LeftY", "LLeft": "-LeftX", "LRight": "+LeftX",
       "RUp": "-RightY", "RDown": "+RightY", "RLeft": "-RightX", "RRight": "+RightX"}


def section(text, name, body):
    """Replace (or add) an INI section."""
    pat = re.compile(r"^\[%s\]\n.*?(?=^\[|\Z)" % re.escape(name), re.S | re.M)
    new = "[%s]\n%s\n\n" % (name, body.strip())
    return pat.sub(lambda m: new, text) if pat.search(text) else text + "\n" + new


def review_ini(text):
    text = section(text, "SPU2/Output", "OutputMuted = false")
    text = section(text, "InputSources", "Keyboard = true\nMouse = false\nSDL = true\nSDLControllerEnhancedMode = false\n"
                   "DInput = false\nXInput = false")
    m = re.search(r"^\[Pad1\]\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
    lines = [l for l in m.group(1).strip().splitlines() if not l.split("=")[-1].strip().startswith("SDL-")]
    for b, s in PAD.items():
        lines.append("%s = SDL-0/%s" % (b, s))
    text = section(text, "Pad1", "\n".join(lines))
    for k, v in (("HideMainWindowWhenRunning", "false"), ("StartFullscreen", "false"),
                 ("PauseOnFocusLoss", "false"), ("ConfirmShutdown", "false")):
        text = re.sub(r"^%s = .*$" % k, "%s = %s" % (k, v), text, flags=re.M)
    return text


def main():
    if not os.path.exists(KEEP):
        shutil.copyfile(INI, KEEP)
    auto = open(KEEP, encoding="utf-8").read()
    open(INI, "w", encoding="utf-8").write(review_ini(auto))
    args = [os.path.join(EMU, "pcsx2-qt.exe"), "-fastboot", "--", DISC]
    try:
        p = subprocess.Popen(args, cwd=EMU)
        if len(sys.argv) == 3:                       # scene jump: poke the go-to-scene routine once booted
            sys.path.insert(0, os.path.join(HERE, "ps2"))
            from pine import Pine
            steps = subprocess.run([sys.executable, os.path.join(HERE, "jump.py"), sys.argv[1], sys.argv[2]],
                                   capture_output=True, text=True).stdout.split()
            time.sleep(14)
            pine = Pine(28132)
            for st in steps:
                _, a, v = st.split(":")
                pine.write32(int(a, 16), int(v, 16))
            print("Scene jump set: start a New Game and it goes to map %s event %s." % tuple(sys.argv[1:]))
        print("Emulator running - close its window when you are done.")
        p.wait()
    finally:
        shutil.copyfile(KEEP, INI)
        print("Automation settings restored.")


if __name__ == "__main__":
    main()
