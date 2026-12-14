# ME1.1 (MIDI Extension 1.1): hardware test

ME1.1 = ME1.0 + `projpc.use_audition()`: a pad of the Program Change view also plays a note on that MIDI track, 50 ms after the program change (MIDI note 48 + the scale root, velocity 100, the track's channel, through the stock transmitter, so Note Tx applies), until the pad is released, another pad or Clear is pushed or the view closes. No note with Shift, while recording, or for a tap shorter than 50 ms. New hook: controller slot 1 (pad release).

Builder `tools/build_me1_1.py`. Image `0x4D358`. Not tested on a unit yet.

- User guide: `docs/MIDI_EXTENSION.md`, `docs/MIDI_EXTENSION.html`
- Test procedure: `docs/MIDI_EXTENSION_TESTPLAN.md`, section 3 (H0..H18)
- Emulation: `tools/emu_projpc.py` (79 checks on ME1.1), `bash tools/test_me1_0.sh`

Installer: `tools/ct_uploader_en.html` (English) or `tools/ct_uploader.html` (Spanish), in bootloader mode.

Recovery: hold Scales + Preset + Note at power-on, then install the official firmware.
