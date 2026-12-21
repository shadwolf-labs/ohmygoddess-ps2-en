"""Which game this project is (Aa Megami-sama, Marvelous Interactive 2007, SLPS-25743, a DVD):
the one place that names the original disc."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISO_NAME = "Aa Megami-sama (Japan).iso"   # Redump SLPS-25743 (CRC32 E3CC3D61), DVD-5, 2048-byte sectors
ORIGINAL = os.path.join(ROOT, ISO_NAME)
TEST = os.path.join(ROOT, "test_j.iso")    # the one test disc, rebuilt in place
BOOT = "SLPS_257.43"


def local_path(name, root=ROOT):
    """The extracted copy of a disc file in work/disc ("SLPS_257.43", "EVT.BIN" ...)."""
    return os.path.join(root, "work", "disc", *name.split("/"))
