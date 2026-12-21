"""Which game this project is (Top o Nerae! GunBuster, Bandai 2004, SLPS-25447, a DVD):
the one place that names the original disc."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISO_NAME = "Top o Nerae! GunBuster (Japan).iso"   # Redump disc 92282 (CRC32 08BF12F2), DVD-5, 2048-byte sectors
ORIGINAL = os.path.join(ROOT, ISO_NAME)
TEST = os.path.join(ROOT, "test_j.iso")             # the one test disc, rebuilt in place
BOOT = "SLPS_254.47"


def local_path(name, root=ROOT):
    """The extracted copy of a disc file in work/disc ("SLPS_254.47", "SCR.BIN" ...)."""
    return os.path.join(root, "work", "disc", *name.split("/"))
