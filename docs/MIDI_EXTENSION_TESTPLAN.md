# MIDI Extension 1.0 / 1.1: test plan

This plan lists all tests for MIDI Extension and their status. Firmware:

| Version | `.syx` SHA-256 |
|---|---|
| `ME1.1` (+ audition note) | `d75920471ddc9bf22849cce62ff4d1067521ecaa58c8a5257ffc505ae3b39ee5` |
| `ME1.0` | `ff68e48ba895c575070dc471feb8408680c166cc96fa861b2aec4ee2df1ad47f` |

Test types:

- **Emulated**: automatic test in `tools/emu_projpc.py`. The firmware runs in the Unicorn emulator from a RAM dump of a running unit. The test calls the real stock functions and the real controller entries.
- **Static**: a check of the image bytes or of the code paths, without execution.
- **Build**: `tools/verify_builds.py` rebuilds every firmware from the official image and compares the `.syx` SHA-256.
- **Hardware**: a test on a real Circuit Tracks. **No hardware test is done yet.**

Run all automatic tests with:

```sh
bash tools/test_me1_0.sh .venv/bin/python
```

## 1. Automatic results (2026-12-14)

| Suite | Result |
|---|---|
| `emu_projpc.py` on ME1.0, sections A..H | 62 of 62 checks pass |
| `emu_projpc.py` on ME1.1, sections A..I | 79 of 79 checks pass |
| `verify_builds.py me1.0 me1.1` | identical (`ff68e48b…`, `d7592047…`) |
| `verify_builds.py` (all builds, includes the changed `midithru.py`) | 684 identical, 2 cannot build without the DSP tool (section 4) |

## 2. Coverage of the required tests

| # | Test | Type | Status |
|---|---|---|---|
| 1 | PC 0 | Emulated (B, E) | Pass: `c2 00` |
| 2 | PC 127 | Emulated (B, E) | Pass: `c3 7f`, page 4 pad 32 |
| 3 | Off sends nothing | Emulated (B) | Pass |
| 4 | Both tracks set | Emulated (B) | Pass: `c2 18`, `c3 4e` |
| 5 | Only MIDI 1 | Emulated (B) | Pass |
| 6 | Only MIDI 2 | Emulated (B) | Pass |
| 7 | Custom channels (10, 16) | Emulated (B) | Pass: `c9 …`, `cf …` |
| 8 | Same channel for both | Emulated (B) | Pass: both sent, MIDI 1 first |
| 9 | PGM Tx off | Emulated (B) | Pass: nothing sent |
| 10 | Immediate project change | Static + emulated (B) | The paths all end in `0x0802FD5C` → `0x0802EEFE`. B runs the load-done handler to the apply entry. Hardware: H2 |
| 11 | Queued project change | Static | `0x0802F77E` → `0x0802F84A` → load → apply. Not emulated (needs the card load). Hardware: H3 |
| 12 | Project change from external MIDI | Static | Same functions as 10 / 11. Hardware: H4 |
| 13 | Pack change | Static | `0x080307E2` → apply at `0x08030868`. Hardware: H5 |
| 14 | Save and reload | Emulated (D) + upstream hardware | The stock save preparation keeps the block. The tail survives a power cycle (upstream SC403D). Hardware: H6 |
| 15 | Copy project | Static | The stock copy writes all 160 780 B. Hardware: H7 |
| 16 | Clear / new project = Off | Emulated (B, C) | Pass: the stock defaults zero the whole tail |
| 17 | Legacy project = Off | Emulated (A, B) | Pass: zero tail and 200 random tails = Off |
| 18 | Corrupt block = Off | Emulated (A) | Pass: each byte changed, value > 128 |
| 19 | Merge routing of unit MIDI | Emulated (G) | Pass: Merge ports 0, 1, 2; Filter 0, 1 |
| 20 | Merge mode cycle and save | Emulated (G) | Pass: cycle and mask `0xC007FFFF` |
| 21 | Merge copy of DIN In | Upstream emulated (`emu_sc38_3.py` on SC38.3, same module code) | Hardware: H9 |
| 22 | Normal notes | Emulated (F) | Pass |
| 23 | CC automation | Not tested | No code of ours is in that path. Hardware: H10 |
| 24 | No duplicates | Static + emulated (B) | One hook, one call per apply. Hardware: H2..H5 count the messages |
| 25 | PCs before the first Note On | Static | The hook is at the apply entry, before the patterns go to the live stores. Hardware: H3 |
| 26 | UI: open, pages, LEDs, Clear, close | Emulated (E) | Pass, 25 checks |
| 27 | UI: no effect outside MIDI views | Emulated (E) | Pass: Synth 1, Drum 1, Mixer |
| 28 | Only hooks and marker changed | Static (H) | Pass: 63 bytes |
| 29 | Old builds unchanged | Build | See section 4 |
| 30 | Start-up | Not testable in emulation | Hardware: H1 |
| 31 | Components backup / restore | Not testable in emulation | Hardware: H8 |
| 32 | Audition: note 50 ms after the PC, not before | Emulated (I) | Pass: nothing at 49 ms, `92 30 64` at 50 ms |
| 33 | Audition: note = 48 + scale root | Emulated (I) | Pass: C = 48, D = 50 |
| 34 | Audition: note off at release, next pad (off before the new PC), Clear, view closed | Emulated (I) | Pass |
| 35 | Audition: short tap, Shift, recording, Note Tx off = no note; playing = note | Emulated (I) | Pass |
| 36 | Audition: MIDI 2 on its channel | Emulated (I) | Pass: `c3 0c`, `93 30 64` |
| 37 | Audition: pad releases the view took do not reach the stock | Emulated (I) | Pass |
| 38 | Audition: the real delay a synth needs | Hardware | H15..H18 |

## 3. Hardware test procedure

### 3.1 Before you start

1. Make a full copy of the microSD card on a computer.
2. Write down the current firmware version (Setup view or Components).
3. Have the official firmware 1.2.1 ready for recovery.
4. Recovery: hold **Scales + Preset + Note** while you switch the unit on. The bootloader starts. Install the official firmware.
5. Use a test pack, not a pack with important projects.
6. Connect a MIDI monitor to USB (for example MIDI Monitor on macOS). Connect a second monitor or a synth to MIDI Out and to the Thru jack if you can.
7. In Setup, set **PGM Tx** on. Note the channels of MIDI 1 and MIDI 2 (default 3 and 4).

### 3.2 Install

1. Start a local web server in the repository (`python3 -m http.server 8000`) and open `http://localhost:8000/tools/ct_uploader_en.html` in Chrome or Edge. Put the unit in bootloader mode (hold Scales + Preset + Note while you switch it on). Push "Allow MIDI access", choose the Circuit Tracks ports and push "Identify the device".
2. Load `circuittracks-4486-ME1_1.syx`. The page must show "MIDI Extension 1.1 (ME1.1)".
3. Send. Restart the unit. Check that the unit starts normally and plays a project.

### 3.3 Tests

Record the result of each test (pass, fail, notes) and the messages on the monitor.

| Id | Steps | Expected result |
|---|---|---|
| H0 | Open MIDI 1 Note view. Hold Shift, push Preset. | The view opens. Preset green. Pads dim white. Octave ▲ on. |
| H0b | Push pad 5. Then Octave ▲ three times, pad 32. Then Clear. Then Shift + Preset. | `C2 04` and then `C2 7F` on the monitor at the pad pushes. Page colours change. Clear: no message. View closes. |
| H0c | Shift + Preset on Synth 1, Drum 1 and in the Mixer. | Nothing happens (stock behaviour). |
| H1 | Set project 1: MIDI 1 = 10, MIDI 2 = 20. Save. Switch off and on. | At start-up: `C2 0A` and `C3 14`, once each, before any note. (Open question: record what you see.) |
| H2 | Transport stopped. Select project 1 on the panel. | `C2 0A`, `C3 14`, once each. |
| H3 | Transport running in project 2. Select project 1. | The change waits for the end of the pattern. The PCs come at the change, once, before the first note of project 1. Note the delay. |
| H4 | From an external device, send a PC on channel 16 (project select) for project 1, program 0 (immediate) and program 64 (queued). | As H2 and H3. The project-select PC of the external device is not sent back. |
| H5 | Change the pack. | The PCs of the loaded project of the new pack (if set) come once. |
| H6 | Change a value, save, load another project, load the project again. | The new value is sent. |
| H7 | Save project 1 to an empty slot (save to another slot). Load the copy. | The same PCs. |
| H8 | Components: back up the pack, restore it to another pack, load project 1 there. | Record if the PCs are still there. |
| H9 | Advanced Setup, Duplicate to each mode. Play notes on a keyboard on MIDI In, select project 1. | Thru: the keyboard on the Thru jack, no PCs there. Out 2: the PCs and the unit's notes on the Thru jack. Merge: both. Filter: the keyboard without the listened channels, no unit MIDI. Switch off and on: the mode stays. |
| H10 | Play a project with MIDI 1 notes and CC automation. Select it and other projects. | Notes and CC as in the official firmware. |
| H11 | Set MIDI 1 and MIDI 2 to the same channel. Select project 1. | Both PCs on that channel, MIDI 1 first. |
| H12 | Set PGM Tx off. Select project 1. Push a pad in the view. | No PC at all. |
| H13 | Load a project made with the official firmware. | No PC. Shift + Preset: no pad green, Clear dim. |
| H14 | New project (clear a project). | No PC. |
| H15 | MIDI 1 view, Shift + Preset. Hold pad 5 for 1 s, then release. | `C2 04`, about 50 ms later `92 30 64` (root C), at the release `82 30 00`. The synth plays the new sound. |
| H16 | Tap a pad very shortly. Hold Shift and push a pad. | Short tap: maybe no note. Shift: the PC only. |
| H17 | Hold pad 1, then push pad 2 while pad 1 is held. | The note of pad 1 off, the PC of pad 2, its note. |
| H18 | Try the synths you use. | Record if the first part of the note has the old sound (the synth needs more than 50 ms). |

### 3.4 After the test

- Keep the MIDI monitor logs.
- Compare the card with the backup if something looks wrong.
- To go back: install the official firmware or another build.

## 4. Build verification

`verify_builds.py` (all builds) must report `ALL IDENTICAL`. This proves that the change in `tools/midithru.py` (the option `use_nomask`, off by default) does not change any upstream build.

Result (2026-12-14, macOS, without the DSP tool): 684 builds identical. `b7.60` and `b760d6` stop with "a DSP line missing from tools/dsp_asm_cache.json": the upstream DSP assembler cache has no entry for some of their DSP lines, so they cannot build without `dsptool`. The same two builds fail in the same way with the original `tools/midithru.py` (checked with `git stash`). This is an upstream issue, not a result of MIDI Extension. A machine with `dsptool` can check them with `DSP_ASM_CACHE_UPDATE=1`.
