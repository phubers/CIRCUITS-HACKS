# Plan: MIDI Extension 1.0 (per-project Program Changes + MIDI Merge)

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
12. [x] Docs: MIDI_EXTENSION_ANALYSIS / MIDI_EXTENSION / MIDI_EXTENSION_TESTPLAN / MIDI_EXTENSION_DEVELOPMENT; CLAUDE.md note.
13. [x] Run `verify_builds.py` and the tests: 684 identical; b7.60 / b760d6 need dsptool (upstream cache gap, same without our change); emu_projpc 62 / 62.

## Files to Modify
- `tools/midithru.py`: an option, default off.
- `tools/verify_builds.py`: new entry.
- `tools/ct_uploader.html`: KNOWN hash of the new `.syx`.
- `.gitignore`: `.venv/`, `.claude/`.
- New: `tools/setmask.py`, `tools/projpc.py`, `tools/build_me1_0.py`, `tools/emu_projpc.py`, `firmware/me1.0/`, `docs/MIDI_EXTENSION*.md`.

## Open Questions
- Start-up: is the boot project applied before the settings (PGM Tx) are applied? Needs hardware.
- Exact delay between a queued transition and the apply (the SD read). Needs hardware.

# Plan: ME1.1, audition note in the Program Change view

## Goal
Pushing a pad in the Program Change view also plays a note on that MIDI track, like the stock audition of Synth 1 / 2, so the user hears the new sound.

## Approach
1. [x] Read the stock audition (0x0804D438): starts 10 ms after the pad, not with Shift or while recording (transport 0x20011034 p0 and p1), stops at the pad release (slot 1, 0x0804D2E0), at the next choice and on a store request.
2. [x] `projpc.use_audition()` (default off, ME1.0 stays identical): note = 48 + scale root ([[0x20041044 + 0x10]]), velocity 100, through the stock transmitter (0x08029EFE / 0x08029F2A, track 2 / 3); 50 ms after the PC (polled in the LED task, HAL tick 0x2000081C); note-off at the pad release (new hook: controller slot 1), at the next pad, at Clear and when the view closes; no note with Shift or while recording; pad presses taken by the view also have their release taken; RAM signature MEP2.
3. [x] `tools/build_me1_1.py`, marker ME1.1, `firmware/me1.1/`, verify_builds, KNOWN in both installer pages.
4. [x] Emulation tests for the audition; ME1.0 tests still pass on ME1.0.
5. [x] Docs: user guides (md + html), test plan, development, analysis, CLAUDE.md.
