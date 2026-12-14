# MIDI Edition 1.0

MIDI Edition 1.0 is a small firmware for the Novation Circuit Tracks. It is the official firmware 1.2.1 (build 4486) with two additions:

1. **Program Changes per project** for the two MIDI tracks.
2. **MIDI Out + Thru** on the second MIDI output (the Merge mode), with the Thru, Out 2 and Filter modes.

Everything else works as in the official firmware. The firmware name on the unit is `ME1.0`.

A single-page HTML version of this guide, with figures, is `docs/MIDI_EDITION.html`.

> **Status:** tested in emulation only. Not yet tested on a real unit. See `docs/MIDI_EDITION_TESTPLAN.md`.

## 1. Program Changes per project

Each project stores one Program Change (PC) for MIDI 1 and one for MIDI 2. Each value is **Off** or a program **0..127**. The default is Off.

### When the unit sends the PCs

The unit sends the PCs each time a project becomes active:

- you select a project on the panel (also when the change waits for the end of the pattern, while the sequencer runs);
- an external device selects a project with a PC on the project channel;
- you change the pack;
- the unit reloads the project after a Novation Components session;
- the unit starts (see "Limits").

The unit sends each PC once per activation, before the first note of the new project.

The unit does **not** send the PCs when a pattern, a scene or a chain changes, or when you start or stop the sequencer.

### Channels and ports

- MIDI 1's PC goes on the channel that MIDI 1 uses now. MIDI 2's PC goes on the channel that MIDI 2 uses now. Set the channels in Components or in the Setup view, as usual.
- MIDI 1's PC comes first, then MIDI 2's PC.
- If both tracks use the same channel, the unit sends both PCs. The receiver keeps the second one.
- The PCs go to USB, MIDI Out and (in the Out 2 and Merge modes) the Thru jack. These are the same ports as the official PCs.
- The global **PGM Tx** setting must be on. With PGM Tx off, the unit sends no PC.
- The official project-select PC on the project channel (channel 16) does not change. It comes before the track PCs.

### Set a program

1. Select MIDI 1 or MIDI 2 (any of its views, for example Note or Preset).
2. Hold **Shift** and push **Preset**. The Program Change view opens. **Preset** is green.
3. Push a pad. The pad gets the program, and the unit sends the PC at once so that you can hear the sound.
4. Push **Save** to keep the value with the project, as usual.

In the view:

| Control | Function |
|---|---|
| Pads 1..32 | Program page × 32 + pad − 1. The selected program is green. |
| Octave ▼ / ▲ | Page 1..4 (programs 0..31, 32..63, 64..95, 96..127). The LED is on when there is a page in that direction. |
| Page colour of the pads | Page 1 dim white, page 2 dim yellow, page 3 dim blue, page 4 dim red. |
| Clear | Off for this track. Clear is bright when a program is set, dim when Off. |
| Shift + Preset | Close the view. |
| Any other button | Close the view. The button then does its normal work. |
| Shift, Play, Record | Work as usual. The view stays open. |

The view opens on the page of the program that is set.

### Old and new projects

- Projects made with the official firmware have no PCs: both tracks are Off.
- A new or cleared project: both tracks are Off.
- **Save**, **save to another slot** and the project copy keep the PCs.
- Each project in each pack has its own PCs.

## 2. MIDI Out + Thru (Merge)

The Thru jack has four modes. Open the Advanced Setup view and push **Duplicate** to go to the next mode:

| Mode | Duplicate LED | Thru jack |
|---|---|---|
| Thru (default) | dim red | A copy of MIDI In (hardware). |
| Out 2 | green | The MIDI of the unit. |
| Merge | yellow | MIDI In and the MIDI of the unit together. |
| Filter | blue | MIDI In without the channels that the unit listens on. |

The unit saves the mode with the other settings.

## 3. Limits

- **Start-up:** the unit loads the last project at start-up. It is not yet known if the PCs go out correctly at that moment. A hardware test must show this.
- **Queued changes:** the PCs go out when the unit loads the new project at the end of the pattern. This can be some milliseconds after the bar line.
- **No delay:** the unit sends the PCs and then the notes at once. Some synths need time after a PC.
- **Thru mode:** in Thru mode the Thru jack is a hardware copy of MIDI In. The PCs of the unit are not on the Thru jack. Use Merge.
- **Filter mode:** the MIDI of the unit (and so the PCs) is not on the Thru jack.
- **SysEx** from MIDI In is not copied to the Thru jack in Merge and Filter.
- **Feedback:** do not set MIDI 1 or MIDI 2 to the project channel (16) when an external device sends the PCs back with PGM Rx on. The unit then changes project.
- **Components:** it is not yet known if a Components backup and restore keeps the PCs.
- **Other firmware:** if you load a MIDI Edition project in an upstream RC6 build and save it there, the PCs are removed. The RC6 data in the project stays correct.

## 4. Install and recovery

Install the `.syx` file with the installer page in bootloader mode, as for every build of this project. The English page is `tools/ct_uploader_en.html` (the Spanish original is `tools/ct_uploader.html`). Open it in Chrome or Edge through a local web server, for example `python3 -m http.server 8000` in the repository and then `http://localhost:8000/tools/ct_uploader_en.html`. Before you install:

- make a backup of the microSD card;
- write down the current firmware version.

To go back to the official firmware: hold **Scales + Preset + Note** while you switch the unit on. This starts the bootloader. Then install the official firmware with Components or the installer.

The MIDI Edition does not write anything to the card except the normal project save.
