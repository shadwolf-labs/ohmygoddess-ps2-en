r"""Play the test disc for a review (copied from Gunbuster PS2 and adapted): our private PCSX2 copy
(captures\pcsx2) in a normal window, with sound and a game controller (SDL: Xbox / PlayStation / most USB pads;
the keyboard keeps working too).

The copy's settings are made for invisible automation (muted, keyboard only). This tool keeps them in
inis\PCSX2.automation.ini, writes the review settings, starts the game, waits until the emulator is closed,
then puts the automation settings back. Don't run tools/run.py or tools/tour.py while a review is open.

  python -X utf8 -I tools/review.py          -> test_j.iso from the start
  python -X utf8 -I tools/review.py R:S      -> jump (test only): Continue your save, on the Stage Select pick
                                                Stage I and say Yes - realm R, stage S loads instead
     realms: 2 Area 1 (stages 1-15), 3/4/5 Area 2A/2B/2C (1-8), 6 Area 3 (1-18), 7 story scenes (1-41)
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
PORT = 28133
SITE_R, SITE_S = 0x107E28, 0x107E34          # map-change request FUN_00107DE8: a0 -> s2 (realm), a1 -> s3 (stage)
OLD_R, OLD_S = 0x0080902D, 0x00A0982D
REALM = 0x218A24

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


def jump(p, r, s):
    """Patch the map-change request once; put it back as soon as realm r is reached."""
    sys.path.insert(0, os.path.join(HERE, "ps2"))
    from pine import Pine
    time.sleep(10)
    pine = Pine(PORT)
    pine.write32(SITE_R, 0x24120000 | r)
    pine.write32(SITE_S, 0x24130000 | s)
    print("Jump set: Continue, pick Stage I on the Stage Select and say Yes -> realm %d stage %d." % (r, s))
    while p.poll() is None:
        try:
            if pine.read32(REALM) == r:
                time.sleep(3)
                pine.write32(SITE_R, OLD_R)
                pine.write32(SITE_S, OLD_S)
                print("Arrived; the game is back to normal.")
                return
        except Exception:
            return
        time.sleep(0.5)


def main():
    if not os.path.exists(KEEP):
        shutil.copyfile(INI, KEEP)
    auto = open(KEEP, encoding="utf-8").read()
    open(INI, "w", encoding="utf-8").write(review_ini(auto))
    args = [os.path.join(EMU, "pcsx2-qt.exe"), "-fastboot", "--", DISC]
    try:
        p = subprocess.Popen(args, cwd=EMU)
        if len(sys.argv) == 2:
            r, s = (int(x) for x in sys.argv[1].split(":"))
            jump(p, r, s)
        print("Emulator running - close its window when you are done.")
        p.wait()
    finally:
        shutil.copyfile(KEEP, INI)
        print("Automation settings restored.")


if __name__ == "__main__":
    main()
