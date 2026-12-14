# MIDI Extension 1.0: analysis

This document records the analysis for MIDI Extension 1.0. It says what the stock firmware does, where the new code connects, and which facts are still open. All addresses are for the official Circuit Tracks firmware 1.2.1 (build 4486). "Stock" means that official firmware without changes.

Evidence levels used in this document:

- **Code**: read in the disassembly (`re/app.asm`, made by `tools/gen_listing.py`).
- **Emulation**: seen when the firmware runs in the Unicorn emulator (`tools/emu_sc05.py` and the tests that use it).
- **Upstream hardware**: tested on a real unit by the upstream project, recorded in `docs/NOTAS.md`.
- **Open**: not known. A hardware test must decide it.

## 1. Scope

MIDI Extension 1.0 adds two functions to the stock firmware:

1. **Per-project Program Changes (PC).** Each project stores one PC for MIDI 1 and one PC for MIDI 2. The value is Off or a program 0..127. When a project becomes active, the unit sends the enabled PCs on the current channel of each MIDI track.
2. **MIDI Out + Thru.** The second MIDI output (the Thru jack) can carry the DIN In data and the MIDI from the unit together. The upstream module `tools/midithru.py` (since RC2) already does this as "Merge". MIDI Extension reuses it with its four modes: Thru, Out 2, Merge and Filter.

## 2. Base firmware decision

The latest upstream release candidate is RC6.01S. Its flash is full:

| Item | RC6.01S |
|---|---|
| Free bytes at the end of the image | about 28 B (image `0x6FFE4` of `0x70000`) |
| Free bytes in the `dspz` gaps | 1, 3, 10 and 34 B |
| Free bytes in dead stock code (`deadruns`) | about 110 B, in parts of 32 B or less |
| Size of the new function | about 500 B (finally 760 B with the view) |
| Shift + Preset | already used (`projinit`) |

Decision (user, 2026-12-14): MIDI Extension 1.0 is built on the stock firmware. It contains `midithru`, a small settings save mask and the new Program Change module. RC6.01S is only a source of code to reuse. See `decisions.md`.

Result: the MIDI Extension image is `0x4D214` bytes. 142 828 B of the application flash stay free.

## 3. How a project becomes active (stock)

### 3.1 The session manager and the RAM record

- The session manager is the object at `0x2003D71C` (SM).
- `[SM + 0x14]` points to the RAM record. The RAM record is the full project file: `0x2740C` (160 780) bytes. (Code, emulation.)
- The project number that is loaded is parameter 8 of the Projects store. (Code.)

### 3.2 Activation paths

| Path | Stock behaviour | Evidence |
|---|---|---|
| Panel, immediate | The project view requests the slot. `0x0802F800` starts the load. | Code |
| Panel, queued (transport running) | The panel requests `slot | 0x40`. `0x0802F77E` keeps the request until the end of the pattern chain. Then `0x0802F84A` executes the load. | Code |
| MIDI PC on the project channel | Program 0..63 = immediate, 64..127 = queued (same functions as above). | Code |
| Pack change | `0x080307E2` reads the new pack's project with a synchronous read (`0x0803C8D4`) and applies it (call at `0x08030868`). | Code |
| Clear project | `0x080306EC` / `0x08030712`: defaults, then apply with flag 1. | Code |
| Start-up | The unit loads the last project at boot. | Code (path), timing open |

All paths end in the same function: **apply session `0x0802EEFE(SM, flag)`**. After a file load, the load-done handler `0x0802FD5C` checks the record header. Then it calls `0x0802F5FE` (version upgrade of a valid file) or `0x0802F5BC` (defaults for an invalid or empty file). Then it calls the apply function. (Code, emulation.)

At the entry of `0x0802EEFE` the new file is already in the RAM record. The patterns of the new project are not yet in the live stores. So no note of the new project can play before this entry. (Code, emulation.)

### 3.3 The tail of the record

- The last 1000 bytes of the record (`0x27024..0x2740B`) contain no stock data. The stock code does not read them for any function. (Code.)
- The stock save writes the full record to the card. The stock load reads the full record. The save preparation `0x0802F63C` does not change the tail. (Code, emulation: test D.)
- The tail survives save, power off and load on a real unit. (Upstream hardware: SC402D / SC403D, 2026-10-13.)
- **New finding:** for a new, cleared or invalid project, the defaults `0x0802F5BC` call `0x0802AD82`, and that function zeroes the full tail (a memset of `0x3E8` bytes at `0x27024`, around `0x0802AF8E`). (Emulation, test C.) The upstream notes did not record this.
- Some factory packs have random data in the tail (pack `02_Shadow Child`: 995 B not zero). (Upstream hardware, 173 sessions checked.) So data of ours in the tail must have a signature and a check value.
- The stock "save to another slot" and the stock project copy write all 160 780 B. So the tail is copied. (Code.)

### 3.4 Where the upstream builds use the tail

A sub-agent mapped every use of the tail by the RC6.01S modules. Result:

- No 8 consecutive bytes are free and kept by all RC6.01S modules.
- Bytes `+105..+127` are never read and never kept by any RC6.01S module. `patchain` only clears `+64..+127` after each load.
- Observation (not confirmed): in RC6.01S, `sdpv` and the `vcf21` sampler both seem to use `+997`. This can be an upstream conflict. It does not affect MIDI Extension.

Decision: the MIDI Extension block is at tail `+108` (record offset `0x27090`). A project that moves between MIDI Extension and RC6.01S keeps its RC6 data. RC6.01S clears the MIDI Extension block after a load, so after a save in RC6.01S both tracks are Off again. See `decisions.md`.

### 3.5 Components

- Novation Components transfers project files through the stock file protocol (`docs/SYSEX_FICHEROS.md`, `docs/COMPONENTS_SYSEX.md`).
- Components writes files of 160 780 B. Data that the upstream builds store **after** the 160 780 B is lost when Components writes a project. (Upstream hardware.) The MIDI Extension block is **inside** the 160 780 B.
- Open: does Components keep the tail bytes inside the file when it backs up and restores a project? A hardware test must check this (see the test plan, test H6).
- During a Components session the unit locks the panel. At the end, if the loaded project changed, the unit reloads it. This reload goes through the apply function, so the PCs are sent again. (Upstream notes, line "Lo que hace la sesión en el aparato".)

## 4. MIDI output (stock)

- The MIDI transmitter object is X = `[[[0x200069E4]] + 0x1C]` = `0x20011334`. (Code, emulation.)
- `[X + 0xC]` points to the channel table. Index 2 = MIDI 1, index 3 = MIDI 2. The values are 0-based channels (0 = channel 1). A RAM dump shows `[0, 1, 2, 3, 9, 0, 1, 9, 15, 15]`, so the default channels of MIDI 1 / MIDI 2 are 3 / 4. (Code, RAM dump.)
- Bit 2 of `[X + 0x18]` is the global "PGM Tx" setting. The stock PC send `0x0802A018(X, port, id, program)` checks it. (Code.)
- The central send is `0x0803BEDA(port mask, message)`. Port mask 7 = USB (port 0), MIDI Out (port 1) and the Out 2 port on the Thru jack (port 2). The router is `0x08020C42`. (Code, emulation.)
- The stock project-select PC goes on the project channel (channel 16 by default). It is sent at the request (queued, from the panel) or at the load (immediate). The new code does not change it. (Code.)

## 5. MIDI Merge (upstream `midithru`)

`tools/midithru.py` (upstream since SC38.3 / RC2) adds two modes to the stock Thru / Out 2 switch:

| Mode | Settings param 2 | Thru jack carries |
|---|---|---|
| Thru (default) | bit 16 = 1 | DIN In, by a hardware switch (GPIOB pin 4) |
| Out 2 | bit 16 = 0 | MIDI from the unit |
| Merge | bit 16 = 0, bit 30 = 1 | DIN In (copied in software) + MIDI from the unit |
| Filter | bit 16 = 0, bit 31 = 1 | DIN In without the channels the unit listens on; no MIDI from the unit |

The toggle is Duplicate in the Advanced Setup view. Its LED: dim red, green, yellow, blue.

Hooks of `midithru`: the input post at `0x08021024`, slot 2 of the output port class `0x0805B60C`, Duplicate in Advanced Setup at `0x080470A0`, the Duplicate LED code at `0x080472F4`.

The stock settings save compares only bits 0..18 of param 2 (`ubfx` at `0x0802D348` and `0x0802D352`). Without a change, a change of bits 30 / 31 alone is not saved. In the upstream builds the SC06 / SC07 helpers `c_m1` / `c_m2` replace these compares and `midithru` widens their mask. MIDI Extension has no SC06 code. So:

- `midithru.use_nomask()` (new option, default off) skips its patch of `c_m1` / `c_m2`. Old builds stay byte-identical.
- `tools/setmask.py` (new) replaces the two `ubfx` instructions by calls to `c_m1` / `c_m2` with the mask `0xC007FFFF` (stock bits 0..18 plus bits 30 and 31).

Known limits of Merge (upstream, unchanged):

- SysEx from the DIN In is not copied to the Thru jack.
- In Thru mode the Thru jack is a hardware copy of DIN In. MIDI from the unit (and so the project PCs) is not on the Thru jack in Thru mode.
- In Filter mode MIDI from the unit is dropped on the Thru jack.

## 6. User interface (stock)

- The controller is `0x20040B10` (vtable `0x0805A100`): slot 0 pad press `0x08033282`, slot 2 button press `0x08033320`, slot 3 button release `0x0803381A`. (Code, emulation.)
- Shift is parameter 0 of `[ctrl + 0xC]` (button 27). With Shift held, the stock drops a press of Preset (button 8). So Shift + Preset is free in the stock firmware. (Code, emulation.)
- `[ctrl + 0x152]` is the track sub-view: MIDI 1 = 18..26, MIDI 2 = 27..35. `[ctrl + 0x14]` parameter 0 = 8 in the Setup mode. (Code, emulation.)
- The LED task `0x08034196(ctrl, frame)` fills 69 halfwords, one per panel LED: 0..31 pads, 32 + button id, 51 / 52 Octave, 55 Clear. It is called at `0x08033B46` and `0x0803415A`. (Code.)

Conflict check: Shift + Preset does not change MIDI template selection. The template selection stays on the Preset view pads, as in stock.

## 7. Design of the new function

### 7.1 Storage

An 8-byte block at tail `+108` (record offset `0x27090`):

| Byte | Content |
|---|---|
| 0, 1 | Magic `'P'`, `'C'` (0x50, 0x43) |
| 2 | Version, 1 |
| 3 | MIDI 1 value |
| 4 | MIDI 2 value |
| 5, 6 | Reserved, 0 (for a future Bank Select) |
| 7 | Check = (sum of bytes 0..6) XOR 0xA5, low byte |

Value 0 = Off. Value 1..128 = program 0..127. A block that fails the check counts as Off. So old projects, new projects and projects with random tail data are Off.

The block is written only when the user sets a value in the new view. The block is in the RAM record, so the stock save writes it to the card.

### 7.2 Transmission

`c_ppapply` replaces the first instruction of the apply function (`push.w` at `0x0802EEFE`). It reads the block from the RAM record. If MIDI 1 is set, it sends `0xC0 | channel, program` on the current MIDI 1 channel. Then the same for MIDI 2. Then it executes the replaced `push.w` and continues at `0x0802EF02`.

- PGM Tx off: nothing is sent.
- Off: nothing is sent for that track.
- Both tracks on the same channel: both PCs are sent, MIDI 1 first. The receiver keeps the last one.
- Port mask 7, the same as the stock PCs and the upstream patch flip.
- Order: the stock project-select PC (if any) comes first, then MIDI 1, then MIDI 2, then the notes of the new project.

### 7.3 The Program Change view

- **Open:** Shift + Preset while a MIDI 1 or MIDI 2 view is shown (not in Setup). The view is for that track.
- **Pads 1..32:** program = page × 32 + pad − 1. A pad sets the value and sends the PC at once (audition). The audition also obeys PGM Tx.
- **Octave ▼ / ▲:** page 1..4. The LED is on when there is a page in that direction.
- **Clear:** Off. The Clear LED is bright when a program is set, dim when Off.
- **Shift + Preset again:** close.
- **Any other button** (Preset, a track or view button, Note, and so on): the view closes and the button does its stock work.
- **Shift, Play and Record** pass through. The view stays open.
- **LEDs:** the pads of the page in the page colour (dim white, dim yellow, dim blue, dim red), the selected program green, Preset green.
- If the shown view changes to a non-MIDI view, the view closes by itself.

The state of the view is in RAM at `0x20045000` (above the heap limit `0x20044E58`) with the signature `MEP1`. The RAM is not cleared on a reset, so random data without the signature means "closed".

## 8. Phase 6: minimal variant

MIDI Extension 1.0 is itself the minimal variant: stock + Merge / Filter + per-project PCs. Nothing else from the upstream builds is included.

| Patch | Source | Dependencies | Flash | RAM |
|---|---|---|---|---|
| Marker `ME1.0` | `build_me1_0.py` | none | 6 B in the version block | none |
| `setmask` | new | `midithru` bits 30 / 31 | 24 B + 2 hooks | none |
| `midithru` | upstream, option `use_nomask` | none in this build | 296 B + 4 hooks | none (settings param 2) |
| `projpc` | new | none | 760 B + 6 hooks | 12 B at `0x20045000` |
| `projpc` with `use_audition` (ME1.1) | new | none | 1 082 B + 7 hooks | 24 B at `0x20045000` |

Total added code: 1 080 B. The static test (H) shows 63 changed bytes in the stock image: only the hooks and the marker.

Conflicts with the upstream builds:

- Shift + Preset is `projinit` in RC6. A future merge into RC6 needs another gesture.
- RAM `0x20045000` is used by `modmx` in the RC builds. A future merge needs another RAM address.
- The tail block at `+108` does not collide with RC6.01S data.

Maintenance: the new code is in two new modules (`setmask.py`, `projpc.py`) and one builder. The only change to an upstream file is the option `midithru.use_nomask()`, which is off by default.

Differences with RC6.01S: MIDI Extension has none of the upstream sound, sequencer or UI functions. It has only Merge / Filter and the PCs.

## 9. The stock audition (for ME1.1)

The Synth 1 / 2 Preset view plays an audition note when you select a patch. (Code.)

- `0x0804D242` (pad of the Preset view) plans `0x0804D438` 10 ms later with the timer `0x0803C432(4, 0, 10, …)`. It skips this when the transport plays and records (`0x0804D2A2`: parameters 0 and 1 of `0x20011034`) or when Shift is held (`[view + 0x1C]`).
- `0x0804D438` computes a C (`72 + 12 × (value − base)`, then octaves down below 140) and plays it through the view's note interface `[view + 0x10]`. With a poly patch it plays a chord: root, + 3, + 7. The scale root is applied later in the note route (the keyboard tables do not depend on the root); in emulation the note at the interface is 48.
- `0x0804D504` stops it. It is called from the pad release (slot 1 of the view, `0x0804D2E0`, when the released pad is the one in `[view + 0x2F]`), from the next choice (`0x0804D29E`) and from a store request (`0x0804D314`).

ME1.1 copies this for the Program Change view, with these differences: the note goes through the stock MIDI transmitter (`0x08029EFE`, the MIDI tracks have no internal sound), it is the absolute note 48 + root (as upstream's MIDI-track audition `c_sdtonic`), one note (the firmware does not know if the external synth is poly), and it waits 50 ms instead of 10 ms, because an external synth needs time to load the new program.

## 10. Open questions (hardware)

1. **Start-up:** the boot project goes through the apply function. Are the MIDI settings (PGM Tx, channels) loaded before that? If not, the boot PCs can use default settings or be missing. The emulator uses a RAM dump of a running unit, so it cannot show the order.
2. **Queued delay:** the time between the end of the pattern chain and the apply (the card read). The PCs are sent at the apply, so they can come some milliseconds after the bar line.
3. **Components:** does a backup and restore keep the tail bytes?
4. **Receivers:** some synths need time after a PC. MIDI Extension sends no delay. A delay is a future option.
5. **Feedback:** if a MIDI 1 / MIDI 2 channel is the project channel (16 by default) and an external loop sends the PC back with PGM Rx on, the unit changes project. Avoid this set-up.
