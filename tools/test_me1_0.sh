#!/usr/bin/env bash
# MIDI Extension 1.0: build, emulation tests and build verification.
#   bash tools/test_me1_0.sh [python]
# Needs stock/circuittracks-firmware-4486-STOCK.bin and re/app.asm (python tools/setup_dev.py --no-dsptool).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${1:-python3}"
OUT="build/me1.0"
STOCK="stock/circuittracks-firmware-4486-STOCK.bin"

"$PY" tools/build_me1_0.py "$STOCK" -o "$OUT"
"$PY" tools/emu_projpc.py "$OUT/circuittracks-4486-ME1_0.bin" "$OUT/manifest.json"
"$PY" tools/verify_builds.py me1.0
"$PY" tools/make_ct_uploader_en.py --check
# ME1.1 (+ the audition note)
"$PY" tools/build_me1_1.py "$STOCK" -o build/me1.1
"$PY" tools/emu_projpc.py build/me1.1/circuittracks-4486-ME1_1.bin build/me1.1/manifest.json
"$PY" tools/verify_builds.py me1.1
