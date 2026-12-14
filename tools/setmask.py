"""MIDI Extension 1.0: the settings save mask for a build made on the stock firmware (no SC06 / SC07 code in it).

The stock (read in the firmware): the device settings are written to the card when the «changed?» function 0x0802D300 finds a difference.  For
settings parameter 2 it compares only bits 0-18 (`ubfx r1, r2, #0, #0x13` at 0x0802D348 and `ubfx r2, r2, #0, #0x13` at 0x0802D352).  The MIDI Thru
modes of tools/midithru.py keep Merge in bit 30 and Filter in bit 31: without this patch a change between Out 2 and Merge / Filter is never saved.

Ours: the two `ubfx` become `bl c_m1` / `bl c_m2`, which keep bits 0-18 (as the stock) and bits 30 / 31.  The same helpers as SC06's (r3 is dead in
the host after 0x0802D352), with the mask 0xC007FFFF: no other bit is added to the compare.
"""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from thumb import Asm, ands_reg, bl, bx_lr, movt, movw  # noqa: E402

SAVE_M1, SAVE_M2 = 0x0802D348, 0x0802D352
OLD_M1, OLD_M2 = bytes.fromhex("c2f31201"), bytes.fromhex("c2f31202")   # ubfx r1, r2, #0, #0x13 / ubfx r2, r2, #0, #0x13
SAVE_MASK = 0xC007FFFF                                                  # stock bits 0-18 + Merge (30) / Filter (31)


def arm_code(base):
    a = Asm(base)
    a.label("c_m1")                                                     # r1 = r2 & mask (the host reloads r2)
    a.emit(movw, 1, SAVE_MASK & 0xFFFF); a.emit(movt, 1, SAVE_MASK >> 16); a.emit(ands_reg, 1, 2); a.emit(bx_lr)
    a.label("c_m2")                                                     # r2 &= mask (r3 is dead in the host)
    a.emit(movw, 3, SAVE_MASK & 0xFFFF); a.emit(movt, 3, SAVE_MASK >> 16); a.emit(ands_reg, 2, 3); a.emit(bx_lr)
    return a.assemble()


def install(img, report, base_addr):
    """Append the two helpers at base_addr and call them from the two compare sites."""
    import ct_fw
    BASE = ct_fw.APP_BASE
    code, labels = arm_code(base_addr)
    img += bytes([0xFF]) * (base_addr - BASE - len(img)) + code
    while len(img) % 4:
        img += bytes([0xFF])
    for site, old, lab in ((SAVE_M1, OLD_M1, "c_m1"), (SAVE_M2, OLD_M2, "c_m2")):
        assert bytes(img[site - BASE:site - BASE + 4]) == old, f"setmask: {site:#x} is not the stock ubfx"
        img[site - BASE:site - BASE + 4] = bl(site, labels[lab])
    return labels, code
