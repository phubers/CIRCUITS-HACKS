# MIDI Extension 1.0: development

This document is for developers who build, change or merge MIDI Extension 1.0. The user guide is `docs/MIDI_EXTENSION.md`. The analysis and the evidence are in `docs/MIDI_EXTENSION_ANALYSIS.md`. The tests are in `docs/MIDI_EXTENSION_TESTPLAN.md`.

## 1. Architecture

MIDI Extension 1.0 = the official firmware 1.2.1 (build 4486) + three modules, appended after the end of the official image (`0x0805CDDC`):

| Order | Module | File | Start | Size | Function |
|---|---|---|---|---|---|
| 1 | Marker | `tools/build_me1_0.py` | version block + `0x20` | 6 B | `ME1.0`, so that the bootloader installs the image |
| 2 | Save mask | `tools/setmask.py` (new) | `0x0805CDDC` | 24 B | Settings param 2 bits 30 / 31 are saved |
| 3 | Merge / Filter | `tools/midithru.py` (upstream) | `0x0805CDF4` | 296 B | Thru, Out 2, Merge, Filter |
| 4 | Program Changes | `tools/projpc.py` (new) | `0x0805CF1C` | 760 B | Storage, send, view |

Image size `0x4D214`. The `manifest.json` of each build lists the labels and the listing of all new code.

**ME1.1** (`tools/build_me1_1.py`) = the same modules with `projpc.use_audition()`: the audition note. `projpc` is then 1 082 B (`0x0805CF1C..0x0805D356`), image `0x4D358`. Without the option `projpc` makes exactly the ME1.0 code, so ME1.0 stays byte-identical.

### 1.1 Hooks

| Address | Stock | New | Module |
|---|---|---|---|
| `0x0802D348` | `ubfx` (param 2 bits 0..18) | `bl c_m1` | setmask |
| `0x0802D352` | `ubfx` (param 2 bits 0..18) | `bl c_m2` | setmask |
| `0x08021024` | `bl` post of a DIN In message | `bl c_thin` | midithru |
| `0x0805B60C` slot 2 | port send `0x0803599A` | `c_thtx` | midithru |
| `0x080470A0` | Duplicate in Advanced Setup | `c_thbtn` | midithru |
| `0x080472F4` | Duplicate LED colour | `c_thled` | midithru |
| `0x0802EEFE` | `push.w` (apply session entry) | `b.w c_ppapply` | projpc |
| `0x0805A100` slot 0 | pad press `0x08033282` | `c_pcpad` | projpc |
| `0x0805A100` slot 2 | button press `0x08033320` | `c_pcbtn` | projpc |
| `0x0805A100` slot 3 | button release `0x0803381A` | `c_pcrel` | projpc |
| `0x0805A100` slot 1 | pad release `0x080332FE` | `c_pcprel` | projpc, ME1.1 only |
| `0x08033B46`, `0x0803415A` | `bl` LED task `0x08034196` | `bl c_pcled` | projpc |

Each `install()` checks the stock bytes at each hook before it patches. A build on another firmware version stops with an error.

### 1.2 Memory

| Kind | Where | Use |
|---|---|---|
| Flash | `0x0805CDDC..0x0805D214` | 1 080 B of new code |
| Project file | record offset `0x27090` (tail + 108), 8 B | PC block per project |
| Settings | param 2 bits 30, 31 | Merge, Filter (upstream layout) |
| RAM | `0x20045000`, 12 B (ME1.0) / 24 B (ME1.1) | View state: signature `MEP1` / `MEP2` (+0), open (+4), track (+5), page (+6), taken buttons bit mask (+8). ME1.1 also: audition state (+7: 0 none, 1 waiting, 2 sounding), taken pads bit mask (+12), time of the PC (+16), note (+20), track (+21), pad (+22) |

The RAM at `0x20045000` is above the heap limit `0x20044E58`. The upstream RC builds use the same address for `modmx`. The RAM is not cleared on a reset, so the state has a signature.

### 1.3 Encoding of the block

| Byte | Content |
|---|---|
| 0, 1 | `'P'`, `'C'` |
| 2 | Version (1) |
| 3 | MIDI 1: 0 = Off, 1..128 = program 0..127 |
| 4 | MIDI 2: same |
| 5, 6 | Reserved, 0 |
| 7 | (sum of bytes 0..6) XOR `0xA5`, low byte |

Example: MIDI 1 = program 0, MIDI 2 = program 127 → `50 43 01 01 80 00 00 b0`.

A reader accepts a block only with the magic, version 1, values ≤ 128 and a correct check byte. Any other block = Off.

### 1.4 MIDI implementation

`c_pcsend(track, value)`:

1. Return if `value` = 0 (Off).
2. Return if bit 2 of `[X + 0x18]` (PGM Tx) is 0. X = `[[[0x200069E4]] + 0x1C]`.
3. Channel = `[[X + 0xC] + 2 + track] & 15`.
4. Message on the stack: `0xC0 | channel`, `value − 1`, 0.
5. `0x0803BEDA(7, message)`: USB, MIDI Out, Out 2 port. `midithru` then decides what goes to the Thru jack.

`c_ppapply` calls `c_pcsend` for MIDI 1 and then for MIDI 2, with the values from the RAM record. Then it runs the replaced `push.w` and jumps to `0x0802EF02`.

### 1.5 UI implementation

- `c_pcbtn` (button press): with the view closed, Shift + Preset opens the view when the mode is not Setup and the sub-view is 18..35 (MIDI 1 / MIDI 2). With the view open: Octave changes the page, Clear sets Off, Shift + Preset closes, Shift / Play / Record go to the stock and the view stays open, all other buttons close the view and go to the stock. The ids of the presses that the view takes are kept in a bit mask.
- `c_pcrel` (button release): a release of a taken press does not go to the stock.
- `c_pcpad` (pad press): with the view open, pads 0..31 set and send the program. Otherwise the stock handler runs.
- `c_pcled` (LED task): it runs the stock LED task first, then paints the view on top. If the sub-view is not a MIDI track, it closes the view.

### 1.6 Audition note (ME1.1)

The stock audition of the Synth 1 / 2 Preset view (`0x0804D438`) was the model: it is planned 10 ms after the pad, skipped with Shift or while the transport plays and records (`0x0804D2A2`: transport `0x20011034` p0 and p1, Shift store `[view + 0x1C]`), and stopped at the release of the same pad (slot 1 of the view, `0x0804D2E0`), at the next choice and on a store request.

- `c_pcpad`: before the new PC, `c_aoff` ends the audition before. After the PC, the pad's bit goes into the taken-pads mask. Without Shift and not recording, the audition waits: note = 48 + `[[0x20041044 + 0x10]]` (the scale root, 0..11), time = `[0x2000081C]` (ms).
- `c_aud` (LED task, each frame of about 10 ms): with the view closed, `c_aoff`. A waiting note starts when 50 ms have passed: `0x08029EFE(X, 2 + track, note, 100)`, the stock transmitter's note-on (Note Tx, the track's channel, ports 7).
- `c_pcprel` (controller slot 1): the release of a taken pad does not reach the stock; the audition's own pad ends it (`0x08029F2A`, note-off).
- Clear (`c_pcbtn`) also calls `c_aoff`.

The note does not go through the sequencer or the recorder, so it is never recorded.

### 1.7 Design decisions

See `decisions.md`:

- built on the stock firmware, not on RC6.01S;
- send at the entry of the apply function;
- block at tail + 108;
- no own clear hook (the stock defaults zero the tail);
- ME1.1: the audition note through the stock transmitter, 48 + root, 50 ms.

## 2. Build on macOS

Tested on macOS 26 (Darwin 25.6) with the python.org Python 3.12. No DSP tools are necessary: MIDI Extension has no DSP code.

### 2.1 One-time set-up

```sh
cd CIRCUITS-HACKS
python3 -m venv .venv
.venv/bin/python -m pip install -r tools/requirements.txt certifi
```

The python.org Python on macOS has no root certificates. Without them `setup_dev.py` stops with `CERTIFICATE_VERIFY_FAILED`. Use the certificates of `certifi`:

```sh
export SSL_CERT_FILE="$(.venv/bin/python -c 'import certifi; print(certifi.where())')"
.venv/bin/python tools/setup_dev.py --no-dsptool
```

`setup_dev.py` downloads the official firmware, checks its SHA-256 (`stock/SHA256SUMS.txt`), clones the reverse-engineering repository into `ext/` and writes the listing `re/app.asm`. `--no-dsptool` skips the DSP tool (it needs cmake and a C++ compiler).

The folders `stock/*.bin`, `re/`, `ext/`, `build/` and `.venv/` are not in git. Never commit them: they contain Novation code.

### 2.2 Build

```sh
.venv/bin/python tools/build_me1_1.py stock/circuittracks-firmware-4486-STOCK.bin -o build/me1.1
.venv/bin/python tools/build_me1_0.py stock/circuittracks-firmware-4486-STOCK.bin -o build/me1.0
```

Output in `build/me1.1/` (and `build/me1.0/`): `circuittracks-4486-ME1_1.bin`, `circuittracks-4486-ME1_1.syx` and `manifest.json`. The builder checks the SHA-256 of the official image first.

### 2.3 Test

```sh
bash tools/test_me1_0.sh .venv/bin/python
```

This builds ME1.0 and ME1.1, runs `tools/emu_projpc.py` on both (62 and 79 checks, a few minutes) and compares the builds with `firmware/me1.0/manifest.json` and `firmware/me1.1/manifest.json`. It also checks that the English installer page is up to date.

To check that no upstream build changed:

```sh
.venv/bin/python tools/verify_builds.py
```

This takes a long time (all builds). The result must be `ALL IDENTICAL`.

## 3. Change the firmware

1. Change `tools/projpc.py` or `tools/setmask.py`.
2. Build and run `tools/emu_projpc.py`. Add a check for each new behaviour.
3. If the `.syx` changes, give the build a new marker (for example `ME1.1`, a new `tools/build_me1_1.py` and `firmware/me1.1/`). The bootloader installs an image only if the version block changes. The marker is 6 bytes: two names with the same first 6 characters do not install over each other.
4. Copy the new `manifest.json` to `firmware/<folder>/`, add the folder to `BUILDS` in `tools/verify_builds.py` and the `.syx` SHA-256 to `KNOWN` in `tools/ct_uploader.html`. Then run `python tools/make_ct_uploader_en.py` to write the English installer page `tools/ct_uploader_en.html` again.
5. Do not change a published build. `verify_builds.py` must stay `ALL IDENTICAL`.
6. Change an upstream module only with an option that is off by default (as `midithru.use_nomask()`).
7. A change that the user sees goes into both user guides: `docs/MIDI_EXTENSION.md` and the single-page `docs/MIDI_EXTENSION.html` (written by hand, no generator).

## 4. Merge with upstream

The upstream repository is Ghillermo/CIRCUIT-HACKS-RC. This repository (phubers/CIRCUITS-HACKS) is a fork.

1. Fetch upstream and merge into `main`.
2. Merge `main` into the MIDI Extension branch.
3. Conflicts can only be in `tools/midithru.py` (the option), `tools/verify_builds.py` (the `BUILDS` list), `tools/ct_uploader.html` (`KNOWN`) and `.gitignore`. Keep both sides. Do not merge `tools/ct_uploader_en.html` by hand: write it again (step 4).
4. Run `python tools/make_ct_uploader_en.py`: upstream adds builds to `tools/ct_uploader.html`, and the English page must get them too. If upstream changed a text of the page, the script stops and names it: add the new text to `TEXTS`. `--check` only tells if the English page is up to date.
5. Run `tools/test_me1_0.sh` and `verify_builds.py`. MIDI Extension is built from the official image and upstream modules, so an upstream change of `midithru.py` changes the MIDI Extension image. In that case make a new MIDI Extension version (section 3).

To bring the function into an upstream RC build later:

- Shift + Preset is `projinit` in RC6: choose another gesture.
- RAM `0x20045000` is `modmx` in the RC builds: choose another address.
- The RC builds have little flash: find room first (`dspz` gaps, `deadruns`).
- The tail block at + 108 is already compatible with RC6.01S data. But RC6 `patchain` clears tail + 64..+ 127 after each load. That must change too.

## 5. Future options (not implemented)

- **Bank Select:** bytes 5 and 6 of the block are reserved for MSB / LSB. Send CC 0 / CC 32 before the PC. A block of version 1 has them at 0, so a version 2 reader can read version 1 blocks.
- **Delay** between the PCs and the first notes.
- **Send again** (for example on Play or on a button).
- **Merge filters** that the user can set (channels, message types).

## 6. Backup and recovery

- Before a hardware test, copy the microSD card to a computer.
- Recovery: hold **Scales + Preset + Note** while you switch the unit on. The bootloader starts. Install the official firmware.
- The firmware code never writes the internal flash or the option bytes. The bootloader (`0x08000000..0x0800FFFF`) is not changed.
