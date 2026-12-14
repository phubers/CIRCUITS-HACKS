"""Circuit Tracks 4486 - MIDI Extension 1.0 (marker "ME1.0") = the official firmware 1.2.1 (build 4486) + three modules, nothing else:
  * tools/setmask.py   the settings save mask keeps bits 30 / 31 (Merge / Filter), as SC07 / SC10 / SC38.3 do in the RC builds;
  * tools/midithru.py  MIDI Thru / Out 2 / Merge / Filter on the second MIDI output (Advanced Setup, Duplicate), unchanged from RC2..RC6.01S;
  * tools/projpc.py    one Program Change per MIDI track (MIDI 1 / MIDI 2) stored in each project, sent at each project activation;
                       Shift + Preset on a MIDI track = the view that sets it.
Documentation: docs/MIDI_EXTENSION.md (use), docs/MIDI_EXTENSION_ANALYSIS.md (the firmware), docs/MIDI_EXTENSION_DEVELOPMENT.md (build, maintenance).

    python tools/build_me1_0.py stock/circuittracks-firmware-4486-STOCK.bin -o build/me1.0
"""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ct_fw  # noqa: E402
import build_shared_channels as sc  # noqa: E402
import setmask, midithru, projpc  # noqa: E402,E401

NAME = "ME1.0"
FILE = "ME1_0"


def build(stock: bytes):
    img = bytearray(stock)
    assert img[sc.MARK_OFF:sc.MARK_OFF + 6] == bytes(6), "the marker's place is not empty"
    img[sc.MARK_OFF:sc.MARK_OFF + 6] = NAME.encode().ljust(6, b"\0")
    midithru.use_nomask()
    report = {}
    for name, mod in (("setmask", setmask), ("midithru", midithru), ("projpc", projpc)):
        at = (ct_fw.APP_BASE + len(img) + 3) & ~3
        labels, code = mod.install(img, report, at)[:2]
        report[name] = dict(arm_start=hex(at), arm_end=hex(at + len(code)), labels={k: hex(v) for k, v in labels.items()},
                            listing=sc.disasm(bytes(code), at))
    report["projpc"].update(block=hex(projpc.blk_off()), block_len=projpc.BLK_LEN, ram=hex(projpc.ST))
    return bytes(img), report


def main(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("stock_bin", type=Path)
    ap.add_argument("-o", "--outdir", type=Path, default=Path("build") / NAME.lower())
    args = ap.parse_args(argv)
    stock = args.stock_bin.read_bytes()
    assert ct_fw.sha256(stock) == (Path(__file__).resolve().parents[1] / "stock/SHA256SUMS.txt").read_text().split()[0], "not the official 4486 image"
    img, report = build(stock)
    syx = ct_fw.encode(img); info = ct_fw.decode(syx); assert info["image"] == img
    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / f"circuittracks-4486-{FILE}.bin").write_bytes(img)
    (args.outdir / f"circuittracks-4486-{FILE}.syx").write_bytes(syx)
    (args.outdir / "manifest.json").write_text(json.dumps(dict(base="circuittracks-firmware-4486 (1.2.1)", marker=NAME, image_size=hex(len(img)),
        image_sha256=ct_fw.sha256(img), syx_sha256=ct_fw.sha256(syx), crc32=hex(info["crc"]), report=report), indent=2))
    print(f"{NAME}: image {len(img):#x} ({0x70000 - len(img)} B free) syx sha {ct_fw.sha256(syx)} crc {info['crc']:#x}")


if __name__ == "__main__":
    main(sys.argv[1:])
