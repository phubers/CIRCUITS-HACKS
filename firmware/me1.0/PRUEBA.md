# ME1.0 (MIDI Extension 1.0): hardware test

ME1.0 = official firmware 1.2.1 (build 4486) + `midithru` (Thru / Out 2 / Merge / Filter, Duplicate in Advanced Setup) + `setmask` (bits 30 / 31 of settings param 2 are saved) + `projpc` (one Program Change for MIDI 1 and one for MIDI 2 per project, sent at each project activation; Shift + Preset in a MIDI 1 / MIDI 2 view = the Program Change view).

Builder `tools/build_me1_0.py`. Image `0x4D214`. Not tested on a unit yet.

- User guide: `docs/MIDI_EXTENSION.md`
- Test procedure (tests H0..H14, backup and recovery): `docs/MIDI_EXTENSION_TESTPLAN.md`, section 3
- Emulation: `tools/emu_projpc.py` (62 checks), `bash tools/test_me1_0.sh`

Installer: `tools/ct_uploader_en.html` (English) or `tools/ct_uploader.html` (Spanish), in bootloader mode.

Recovery: hold Scales + Preset + Note at power-on, then install the official firmware.
