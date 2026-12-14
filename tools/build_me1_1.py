"""Circuit Tracks 4486 - MIDI Extension 1.1 (marker "ME1.1") = ME1.0 + projpc.use_audition(): a pad of the Program Change view also plays a note
on that MIDI track (the scale root at note 48 + root, velocity 100), 50 ms after the program change, until the pad is released; not with Shift,
not while recording.

    python tools/build_me1_1.py stock/circuittracks-firmware-4486-STOCK.bin -o build/me1.1
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_me1_0 as base  # noqa: E402
import projpc  # noqa: E402

base.NAME = "ME1.1"
base.FILE = "ME1_1"
projpc.use_audition()

if __name__ == "__main__":
    ap_default = ["-o", str(Path("build") / "me1.1")] if "-o" not in sys.argv and "--outdir" not in sys.argv else []
    base.main(sys.argv[1:] + ap_default)
