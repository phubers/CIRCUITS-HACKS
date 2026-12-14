# Plan: MIDI Edition 1.0 (per-project Program Changes + MIDI Merge)

## Goal
A minimal firmware build on the official Circuit Tracks 1.2.1 (build 4486) with MIDI Thru / Out 2 / Merge / Filter and one Program Change per MIDI track stored in each project, sent at each project activation.

## Approach
1. [x] Set up the tool chain (venv, `setup_dev.py --no-dsptool`), verify RC6.01 / RC6.01S build identically.
2. [x] Create branch `feature/project-program-changes`.
3. [x] Analyse: project activation paths, PC send path, MIDI channels, session record, flash and RAM room.
4. [x] Decision (user, 2026-12-14): minimal build on stock, not on RC6.01S (RC6.01S has no flash left).
5. [x] Choose a session-tail offset that no RC6.01S module uses (sub-agent tail map): tail + 108 (record 0x27090).
6. [x] `tools/midithru.py`: option to skip its save-mask patch (default unchanged).
7. [x] `tools/setmask.py`: settings save mask 0xC007FFFF at the two stock compare sites (bits 30 / 31 of Merge / Filter).
8. [x] `tools/projpc.py`: storage block, send at apply entry, Shift + Preset view. No clear hook: the stock defaults zero the whole tail (found in emulation).
9. [x] `tools/build_me1_0.py`: stock + setmask + midithru + projpc, marker `ME1.0`.
10. [x] `tools/emu_projpc.py`: emulation tests; Merge test adapted for the minimal build.
11. [x] `firmware/me1.0/` (manifest, PRUEBA.md), `verify_builds.py` entry, uploader KNOWN hash.
12. [x] Docs: MIDI_EDITION_ANALYSIS / MIDI_EDITION / MIDI_EDITION_TESTPLAN / MIDI_EDITION_DEVELOPMENT; CLAUDE.md note.
13. [x] Run `verify_builds.py` and the tests: 684 identical; b7.60 / b760d6 need dsptool (upstream cache gap, same without our change); emu_projpc 62 / 62.

## Files to Modify
- `tools/midithru.py`: an option, default off.
- `tools/verify_builds.py`: new entry.
- `tools/ct_uploader.html`: KNOWN hash of the new `.syx`.
- `.gitignore`: `.venv/`, `.claude/`.
- New: `tools/setmask.py`, `tools/projpc.py`, `tools/build_me1_0.py`, `tools/emu_projpc.py`, `firmware/me1.0/`, `docs/MIDI_EDITION*.md`.

## Open Questions
- Start-up: is the boot project applied before the settings (PGM Tx) are applied? Needs hardware.
- Exact delay between a queued transition and the apply (the SD read). Needs hardware.
