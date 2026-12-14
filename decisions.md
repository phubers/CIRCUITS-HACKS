## 2026-12-14: MIDI Extension is built on the stock firmware, not on RC6.01S
**Context:** RC6.01S has about 28 B of flash free at the end of its image and about 160 B more in gaps of at most 34 B. The new feature needs about 500 B. In RC6.01S, Shift + Preset is already used (`projinit`).
**Decision:** MIDI Extension 1.0 = official 1.2.1 (build 4486) + `midithru` (Thru / Out 2 / Merge / Filter) + a settings save mask + the new per-project Program Change module. RC6.01S is the reference for reused code only.
**Rationale:** Enough flash, low risk, the Novation workflow stays as it is, and the user's long-term goal is a minimal variant. Chosen by the user.

## 2026-12-14: Program Changes are sent at the entry of the session apply (0x0802EEFE)
**Context:** Immediate, queued, MIDI-initiated and pack-change activations all end in the stock "apply session" function. At its entry the new project file is already in the RAM record; its patterns are not yet in the live stores.
**Decision:** Hook the entry of 0x0802EEFE. Read the block from the RAM record and send the enabled Program Changes there.
**Rationale:** One hook covers all activation paths, sends once per activation, and sends before any note of the new project can play.

## 2026-12-14: The Program Change block is at session tail + 108
**Context:** The 1000 B tail of the session record (0x27024..0x2740B) is kept by the stock firmware on save and load. The upstream builds use parts of it. In RC6.01S no 8 consecutive bytes are free for good, but no RC6.01S module reads or keeps bytes + 105..+ 127 (patchain clears + 64..+ 127 after each load).
**Decision:** An 8-byte block at tail + 108 (record offset 0x27090): magic "PC", version 1, MIDI 1 value, MIDI 2 value, 2 reserved bytes, check byte. A value 0 = Off, 1..128 = program 0..127.
**Rationale:** The block survives the stock save, load and copy. It does not collide with the data of the upstream builds, so a project can move between MIDI Extension and RC6.01S without damage to RC6 data. The magic and the check byte reject the random data in the tail of some factory packs.

## 2026-12-14: No code of ours clears the block for a new or cleared project
**Context:** In emulation, the stock defaults (0x0802F5BC, which calls 0x0802AD82) zero the whole 1000 B tail for a new, cleared or invalid project.
**Decision:** Remove the planned new-project hook.
**Rationale:** Fewer hooks, less risk. A new project has no block, so both tracks are Off.

## 2026-12-14: ME1.1 adds an audition note to the Program Change view
**Context:** The user asked whether selecting a program also plays a note, as the Synth 1 / 2 Preset view does. In the stock firmware that audition starts 10 ms after the pad, stops at the release of the pad, and is skipped with Shift or while recording (read in the code at 0x0804D242..0x0804D504). The user chose to build it with a 50 ms pause.
**Decision:** `projpc.use_audition()`, a new build ME1.1 (ME1.0 stays byte-identical). Note = 48 + scale root, velocity 100, through the stock MIDI transmitter (Note Tx and the track's channel apply), 50 ms after the PC, until the pad release, the next pad, Clear or the view closing. No note with Shift or while recording.
**Rationale:** The same behaviour as the stock audition, which users know. The transmitter route needs no own channel logic and is never recorded. The pause gives external synths time to load the program; 50 ms is a start value for hardware tests.

## 2026-12-14: Name "MIDI Extension"
**Context:** The brief called the work "MIDI Edition". The user found that name meaningless.
**Decision:** The name is "MIDI Extension". The docs are `docs/MIDI_EXTENSION*.md` and `docs/MIDI_EXTENSION.html`. The markers ME1.0 / ME1.1, the builders `build_me1_*.py` and the file names `ME1_x` stay.
**Rationale:** The build extends the stock firmware with MIDI functions; it is not a separate edition. "ME" also fits "MIDI Extension", and a new marker would change the images and their checksums.
