"""MIDI Extension 1.0: one Program Change per MIDI track (MIDI 1 / MIDI 2) stored in each project and sent when the project becomes active.

The stock (read in the firmware; docs/MIDI_EXTENSION_ANALYSIS.md has the detail):
  * the session manager 0x2003D71C keeps the project file in a RAM record ([SM + 0x14], 0x2740C bytes).  The stock has no data of its own in the
    record's last 1000 bytes (0x27024..0x2740B, «the tail»): it saves and loads them with the file and only zeroes them for a new project (below);
  * every activation of a project ends in the «apply session» function 0x0802EEFE(SM, flag): the load-done handler 0x0802FD5C (immediate, queued and
    MIDI-requested changes), the pack change 0x080307E2 and «clear project» (0x080306EC).  At its entry the new file is in the record already;
  * a new, cleared or invalid project gets its defaults from 0x0802F5BC first: 0x0802AD82 -> 0x0802AF8E zeroes the whole tail (memset of 0x3E8
    bytes at 0x27024, found in emulation): such a project has no block, so it is Off without any code of ours;
  * the MIDI transmitter X = [[[0x200069E4]] + 0x1C] (0x20011334): [X + 0xC] = the channel table (index 2 = MIDI 1, 3 = MIDI 2, 0-based channels),
    bit 2 of [X + 0x18] = PGM Tx (the gate the stock's own program-change send 0x0802A018 uses); 0x0803BEDA(7, message) = the central send (USB,
    MIDI Out, Out 2 port);
  * the controller 0x20040B10 (vtable 0x0805A100: slot 0 pad press 0x08033282, slot 2 button press 0x08033320, slot 3 button release 0x0803381A);
    Shift = p0 of [ctrl + 0xC]; [ctrl + 0x152] = the track sub-view (MIDI 1 = 18..26, MIDI 2 = 27..35); [ctrl + 0x14] p0 = 8 in the Setup mode;
    with Shift held the stock drops Preset (button 8): Shift + Preset does nothing;
  * the LED task 0x08034196(ctrl, frame) fills 69 halfwords, one per panel LED (0-31 pads, 32 + button, 51 / 52 Octave, 55 Clear), called at
    0x08033B46 and 0x0803415A.

Ours:
  * a block of 8 bytes in the tail at TAIL + T_OFF: 'P', 'C', version 1, MIDI 1, MIDI 2 (0 = Off, 1..128 = program 0..127), two reserved bytes (0), a
    check byte = (sum of bytes 0..6) xor 0xA5.  A block that does not check = Off (old projects, other mods' bytes);
  * c_ppapply at the entry of 0x0802EEFE: MIDI 1's then MIDI 2's program change, on the track's current channel, when PGM Tx is on, through 0x0803BEDA;
  * the view: Shift + Preset with a MIDI 1 / MIDI 2 sub-view shown (not in Setup) opens it for that track; pads 1-32 = programs page × 32 + 0..31,
    a pad sets and sends the program; Octave ▼ / ▲ = page 1..4; Clear = Off; Shift + Preset again = closed; Preset, any view / track button and the
    other buttons close it and do their stock work; Shift, Play and Record pass through it.  LEDs: the page's pads in the page's dim colour, the
    chosen program green, Octave ▼ / ▲ lit while there is a page that way, Preset green, Clear bright with a program set.  The state lives in RAM
    (ST, with a signature: the RAM is not cleared on a reset); a pressed button the view took also has its release taken.
"""
from __future__ import annotations
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from thumb import (Asm, adds_imm8, adds_reg, add_sp_imm, ands_reg, b, b_cond, b_w, bics_reg, bl, bx_lr, cbz, cmp_imm, cmp_reg, eors_reg, h,  # noqa: E402
                   ldr_imm, ldr_sp, ldrb_imm, ldrb_reg, ldrb_w, lsls_imm, lsls_reg, lsrs_imm, lsrs_reg, mov_reg, movs_imm, movt, movw, orrs_reg,
                   pop_list, push_list, raw, str_imm, strb_imm, strh_imm, strh_w_imm, sub_sp_imm, subs_imm3, subs_imm8, subs_reg, tst_reg)

# ---- the stock
SM = 0x2003D71C                       # the session manager; [SM + 0x14] = the RAM record of the project file
REC = 0x14
TAIL = 0x27024                        # the record's tail (1000 B): the stock keeps it with the file, no stock data in it
CTX_PTR = 0x200069E4                  # [[CTX_PTR]] = L; [L + 0x1C] = the MIDI transmitter X
SEND = 0x0803BEDA                     # send(port mask, message)
PORTS = 7                             # USB, MIDI Out, Out 2 (as the stock's program changes)
PARAM_GET = 0x0803542C
APPLY = 0x0802EEFE                    # apply session(SM, flag): its first instruction (push.w) moves into c_ppapply
APPLY_OLD = bytes.fromhex("2de9f84f")  # push.w {r3, r4, r5, r6, r7, r8, sb, sl, fp, lr}
DEFAULTS = 0x0802F5BC                 # the new-project defaults: zero the tail (0x0802AD82); then b.w 0x08029A00 at 0x0802F5FA
CTRL_VT = 0x0805A100                  # the controller's vtable
PAD_PRESS, BTN_PRESS, BTN_RELEASE = 0x08033282, 0x08033320, 0x0803381A
LED_TASK, LED_CALLS = 0x08034196, (0x08033B46, 0x0803415A)
SUBVIEW = 0x152                       # [ctrl + 0x152]: the track sub-view, 9 × track + view for MIDI 1 / 2
MIDI_SV0, MIDI_SV_N, MIDI2_SV = 18, 18, 9  # MIDI 1 = 18..26, MIDI 2 = 27..35
MODE_SETUP = 8
BTN_PRESET, BTN_RECORD, BTN_PLAY, BTN_OCT_DN, BTN_OCT_UP, BTN_CLEAR, BTN_SHIFT = 8, 16, 17, 19, 20, 23, 27
LED_PRESET, LED_OCT_DN, LED_OCT_UP, LED_CLEAR = 40, 51, 52, 55

# ---- ours
T_OFF = 108                           # the block's place in the tail: + 105..127 is the one stretch no RC6.01S module reads or keeps (patchain only
                                      # clears it after a load), so a project moved between the two firmwares is never misread (MIDI_EXTENSION_ANALYSIS.md)
BLK_LEN, MAGIC0, MAGIC1, VERSION, CHECK_XOR = 8, 0x50, 0x43, 1, 0xA5
ST = 0x20045000                       # RAM state (above the heap's limit 0x20044E58; the same address served the RC builds' modmx)
ST_MAGIC = 0x3150454D                 # "MEP1"
O_OPEN, O_TRACK, O_PAGE, O_TAKEN = 4, 5, 6, 8
PAGES = 4
COL_PAGE = (0x02, 0x2E, 0x0F, 0x55)   # dim white, dim yellow, dim blue, dim red (codes the RC builds use for these dim colours)
COL_SEL = 0x17                        # green: the project's program
COL_ON, COL_DIM = 0x01, 0x02          # white, dim white
COL_VIEW = 0x17                       # Preset while the view is open

# ---- ME1.1: the audition note (use_audition; off = ME1.0, byte-identical)
AUDITION = False
PAD_RELEASE = 0x080332FE              # controller slot 1
TX_NOTE_ON, TX_NOTE_OFF = 0x08029EFE, 0x08029F2A  # the transmitter's (tx, track id, note, velocity): Note Tx (bit 0 of [tx + 0x18]), the track's channel
HAL_TICK = 0x2000081C                 # the millisecond clock
TRANSPORT = 0x20011034                # p0 playing, p1 recording (the stock audition 0x0804D2A2 skips with both)
KEYBOARD = 0x20041044                 # [[KEYBOARD + 0x10]] = the scale root, 0..11
AUD_BASE, AUD_VEL, AUD_DELAY = 48, 100, 50  # the note = 48 + root (as upstream's MIDI-track audition), velocity, ms after the PC
ST_MAGIC2 = 0x3250454D                # "MEP2": the state with the audition fields
O_AST, O_PTAKEN, O_ATIME, O_ANOTE, O_ATRK, O_APAD = 7, 12, 16, 20, 21, 22   # 0 none / 1 waiting / 2 sounding; pads taken (bit mask)


def use_audition():
    """ME1.1: a pad of the Program Change view also plays a note on that MIDI track, AUD_DELAY ms after the program change, until the pad is
    released (as the stock audition of the Synth 1 / 2 Preset view: not with Shift, not while recording); the pad presses the view takes have
    their releases taken too (controller slot 1)."""
    global AUDITION, ST_MAGIC
    AUDITION = True
    ST_MAGIC = ST_MAGIC2


def popw(regs, lr=False): return h(0xE8BD) + h(sum(1 << r for r in regs) | (1 << 14 if lr else 0))


def blk_off():
    assert T_OFF is not None and 0 <= T_OFF and T_OFF + BLK_LEN <= 1000, "projpc.T_OFF"
    return TAIL + T_OFF


def arm_code(base):
    a = Asm(base)
    E = a.emit
    def imm32(rd, v): E(movw, rd, v & 0xFFFF); E(movt, rd, v >> 16 & 0xFFFF)
    BLK = blk_off()

    # ---- c_pcblk -> r0 = the block in the RAM record, or 0; clobbers r1
    a.label("c_pcblk")
    imm32(0, SM); E(ldr_imm, 0, 0, REC); E(cbz, "bk_x", 0)
    imm32(1, BLK); E(adds_reg, 0, 0, 1)
    a.label("bk_x"); E(bx_lr)

    # ---- c_pcok(r0 = block) -> r0 = 1 valid, 0 not; clobbers r1-r3
    a.label("c_pcok")
    E(push_list, [4], lr=True)
    E(mov_reg, 4, 0)
    for off, want in ((0, MAGIC0), (1, MAGIC1), (2, VERSION)):
        E(ldrb_imm, 1, 4, off); E(cmp_imm, 1, want); E(b_cond, "ok_n", "ne")
    for off in (3, 4):
        E(ldrb_imm, 1, 4, off); E(cmp_imm, 1, 128); E(b_cond, "ok_n", "hi")
    E(movs_imm, 2, 0); E(movs_imm, 3, 0)
    a.label("ok_l"); E(ldrb_reg, 1, 4, 3); E(adds_reg, 2, 2, 1); E(adds_imm8, 3, 1); E(cmp_imm, 3, BLK_LEN - 1); E(b_cond, "ok_l", "lo")
    E(movs_imm, 1, CHECK_XOR); E(eors_reg, 2, 1); E(lsls_imm, 2, 2, 24); E(lsrs_imm, 2, 2, 24)
    E(ldrb_imm, 1, 4, BLK_LEN - 1); E(cmp_reg, 1, 2); E(b_cond, "ok_n", "ne")
    E(movs_imm, 0, 1); E(pop_list, [4], pc=True)
    a.label("ok_n"); E(movs_imm, 0, 0); E(pop_list, [4], pc=True)

    # ---- c_pcsum(r0 = block): the check byte written; clobbers r1-r3
    a.label("c_pcsum")
    E(movs_imm, 2, 0); E(movs_imm, 3, 0)
    a.label("sm_l"); E(ldrb_reg, 1, 0, 3); E(adds_reg, 2, 2, 1); E(adds_imm8, 3, 1); E(cmp_imm, 3, BLK_LEN - 1); E(b_cond, "sm_l", "lo")
    E(movs_imm, 1, CHECK_XOR); E(eors_reg, 2, 1); E(strb_imm, 2, 0, BLK_LEN - 1); E(bx_lr)

    # ---- c_pcget(r0 = track 0 MIDI 1 / 1 MIDI 2) -> r0 = 0 Off, 1..128 program + 1; clobbers r1-r3
    a.label("c_pcget")
    E(push_list, [4, 5, 6], lr=True)
    E(mov_reg, 4, 0); E(bl, "c_pcblk"); E(mov_reg, 5, 0); E(cbz, "gt_0", 0)
    E(bl, "c_pcok"); E(cmp_imm, 0, 0); E(b_cond, "gt_0", "eq")
    E(adds_reg, 0, 5, 4); E(ldrb_imm, 0, 0, 3); E(pop_list, [4, 5, 6], pc=True)
    a.label("gt_0"); E(movs_imm, 0, 0); E(pop_list, [4, 5, 6], pc=True)

    # ---- c_pcput(r0 = track, r1 = 0 Off / 1..128): written in the RAM record (a block that does not check is made new); clobbers r0-r3
    a.label("c_pcput")
    E(push_list, [4, 5, 6], lr=True)
    E(mov_reg, 4, 0); E(mov_reg, 6, 1)
    E(bl, "c_pcblk"); E(mov_reg, 5, 0); E(cbz, "pt_x", 0)
    E(bl, "c_pcok"); E(cmp_imm, 0, 0); E(b_cond, "pt_h", "ne")
    E(movs_imm, 0, MAGIC0); E(strb_imm, 0, 5, 0); E(movs_imm, 0, MAGIC1); E(strb_imm, 0, 5, 1)
    E(movs_imm, 0, VERSION); E(strb_imm, 0, 5, 2); E(movs_imm, 0, 0)
    for off in (3, 4, 5, 6):
        E(strb_imm, 0, 5, off)
    a.label("pt_h"); E(adds_reg, 0, 5, 4); E(strb_imm, 6, 0, 3)
    E(mov_reg, 0, 5); E(bl, "c_pcsum")
    a.label("pt_x"); E(pop_list, [4, 5, 6], pc=True)

    # ---- c_pcsend(r0 = track, r1 = 1..128): [0xC0 | the track's channel, program] through the central send, only with PGM Tx on; clobbers r0-r3
    a.label("c_pcsend")
    E(push_list, [4, 5, 6], lr=True)
    E(sub_sp_imm, 8)
    E(mov_reg, 4, 0); E(mov_reg, 5, 1)
    imm32(0, CTX_PTR); E(ldr_imm, 0, 0, 0); E(cbz, "sd_x", 0); E(ldr_imm, 0, 0, 0); E(cbz, "sd_x", 0)
    E(ldr_imm, 6, 0, 0x1C); E(cbz, "sd_x", 6)
    E(ldrb_imm, 0, 6, 0x18); E(lsls_imm, 0, 0, 29); E(b_cond, "sd_x", "pl")              # PGM Tx (bit 2)
    E(ldr_imm, 0, 6, 0xC); E(adds_reg, 0, 0, 4); E(ldrb_imm, 0, 0, 2)                    # the channel: MIDI 1 = table + 2, MIDI 2 = + 3
    E(movs_imm, 1, 15); E(ands_reg, 0, 1); E(movs_imm, 1, 0xC0); E(orrs_reg, 0, 1)
    E(mov_reg, 1, 13); E(strb_imm, 0, 1, 0)
    E(subs_imm3, 0, 5, 1); E(strb_imm, 0, 1, 1); E(movs_imm, 0, 0); E(strb_imm, 0, 1, 2)
    E(movs_imm, 0, PORTS); E(bl, SEND)
    a.label("sd_x"); E(add_sp_imm, 8); E(pop_list, [4, 5, 6], pc=True)

    # ---- c_ppapply (b.w from the entry of 0x0802EEFE: r0 = SM, r1 = flag): MIDI 1's and MIDI 2's program changes, then the stock
    a.label("c_ppapply")
    E(push_list, [0, 1, 2, 3, 4], lr=True)
    for t in (0, 1):
        E(movs_imm, 0, t); E(bl, "c_pcget"); E(cbz, f"ap_{t}", 0)
        E(mov_reg, 1, 0); E(movs_imm, 0, t); E(bl, "c_pcsend")
        a.label(f"ap_{t}")
    E(raw, popw([0, 1, 2, 3, 4], lr=True))
    E(raw, APPLY_OLD); E(b_w, APPLY + 4)

    # ---- c_stok -> r0 = ST, made valid (closed, nothing taken) if its signature is not there; clobbers r1, r2
    a.label("c_stok")
    imm32(0, ST); E(ldr_imm, 1, 0, 0); imm32(2, ST_MAGIC); E(cmp_reg, 1, 2); E(b_cond, "so_x", "eq")
    E(str_imm, 2, 0, 0); E(movs_imm, 1, 0); E(str_imm, 1, 0, O_OPEN); E(str_imm, 1, 0, O_TAKEN)
    if AUDITION: E(str_imm, 1, 0, O_PTAKEN)                                                  # (O_OPEN's word also clears O_AST)
    a.label("so_x"); E(bx_lr)

    if AUDITION:
        # ---- c_tx -> r0 = the transmitter X, or 0; clobbers nothing else
        a.label("c_tx")
        imm32(0, CTX_PTR); E(ldr_imm, 0, 0, 0); E(cbz, "tx_x", 0); E(ldr_imm, 0, 0, 0); E(cbz, "tx_x", 0); E(ldr_imm, 0, 0, 0x1C)
        a.label("tx_x"); E(bx_lr)

        # ---- c_aoff: a sounding audition note off; the audition ended (also a waiting one); clobbers r0-r3
        a.label("c_aoff")
        E(push_list, [4], lr=True)
        E(bl, "c_stok"); E(mov_reg, 4, 0)
        E(ldrb_imm, 0, 4, O_AST); E(cmp_imm, 0, 2); E(b_cond, "ao_c", "ne")
        E(bl, "c_tx"); E(cbz, "ao_c", 0)
        E(ldrb_imm, 1, 4, O_ATRK); E(adds_imm8, 1, 2); E(ldrb_imm, 2, 4, O_ANOTE); E(movs_imm, 3, 0); E(bl, TX_NOTE_OFF)
        a.label("ao_c"); E(movs_imm, 0, 0); E(strb_imm, 0, 4, O_AST); E(pop_list, [4], pc=True)

        # ---- c_aud (LED task, every frame): the view closed = the note off; a waiting note starts AUD_DELAY ms after the PC; clobbers r0-r3
        a.label("c_aud")
        E(push_list, [4], lr=True)
        E(bl, "c_stok"); E(mov_reg, 4, 0)
        E(ldrb_imm, 0, 4, O_AST); E(cmp_imm, 0, 0); E(b_cond, "au_x", "eq")
        E(ldrb_imm, 1, 4, O_OPEN); E(cmp_imm, 1, 0); E(b_cond, "au_o", "ne")
        E(bl, "c_aoff"); E(b, "au_x")
        a.label("au_o"); E(cmp_imm, 0, 1); E(b_cond, "au_x", "ne")
        imm32(1, HAL_TICK); E(ldr_imm, 1, 1, 0); E(ldr_imm, 2, 4, O_ATIME); E(subs_reg, 1, 1, 2)
        E(cmp_imm, 1, AUD_DELAY); E(b_cond, "au_x", "lo")
        E(bl, "c_tx"); E(cbz, "au_z", 0)
        E(ldrb_imm, 1, 4, O_ATRK); E(adds_imm8, 1, 2); E(ldrb_imm, 2, 4, O_ANOTE); E(movs_imm, 3, AUD_VEL); E(bl, TX_NOTE_ON)
        E(movs_imm, 0, 2); E(strb_imm, 0, 4, O_AST); E(b, "au_x")
        a.label("au_z"); E(movs_imm, 0, 0); E(strb_imm, 0, 4, O_AST)
        a.label("au_x"); E(pop_list, [4], pc=True)

        # ---- c_pcprel (controller slot 1: r0 = ctrl, r1 = pad): the release of a pad the view took is taken; the audition's pad = its note off
        a.label("c_pcprel")
        E(push_list, [0, 1, 4], lr=True)
        E(mov_reg, 4, 1); E(bl, "c_stok")
        E(ldr_imm, 1, 0, O_PTAKEN); E(movs_imm, 2, 1); E(lsls_reg, 2, 4); E(tst_reg, 1, 2); E(b_cond, "rp_f", "eq")
        E(bics_reg, 1, 2); E(str_imm, 1, 0, O_PTAKEN)
        E(ldrb_imm, 1, 0, O_AST); E(cmp_imm, 1, 0); E(b_cond, "rp_t", "eq")
        E(ldrb_imm, 1, 0, O_APAD); E(cmp_reg, 1, 4); E(b_cond, "rp_t", "ne")
        E(bl, "c_aoff")
        a.label("rp_t"); E(pop_list, [0, 1, 4], pc=True)
        a.label("rp_f"); E(raw, popw([0, 1, 4], lr=True)); E(b_w, PAD_RELEASE)

    # ---- c_pcpad (controller slot 0: r0 = ctrl, r1 = pad, r2 = velocity): with the view open, pads 1-32 set and send a program
    a.label("c_pcpad")
    E(push_list, [0, 1, 2, 4, 5], lr=True)
    E(bl, "c_stok")
    E(ldrb_imm, 1, 0, O_OPEN); E(cmp_imm, 1, 0); E(b_cond, "pp_f", "eq")
    E(ldr_sp, 1, 4); E(cmp_imm, 1, 32); E(b_cond, "pp_f", "hs")
    E(ldrb_imm, 2, 0, O_PAGE); E(lsls_imm, 2, 2, 5); E(adds_reg, 1, 1, 2); E(adds_imm8, 1, 1)
    E(ldrb_imm, 4, 0, O_TRACK); E(mov_reg, 5, 1)
    if AUDITION: E(bl, "c_aoff"); E(mov_reg, 1, 5)                                           # the audition before ends first, then the new PC
    E(mov_reg, 0, 4); E(bl, "c_pcput")
    E(mov_reg, 0, 4); E(mov_reg, 1, 5); E(bl, "c_pcsend")
    if AUDITION:
        # the pad's release is taken; a new audition waits AUD_DELAY ms (not with Shift, not while recording)
        E(bl, "c_stok"); E(mov_reg, 5, 0)
        E(ldr_imm, 0, 5, O_PTAKEN); E(movs_imm, 1, 1); E(ldr_sp, 2, 4); E(lsls_reg, 1, 2); E(orrs_reg, 0, 1); E(str_imm, 0, 5, O_PTAKEN)
        E(ldr_sp, 0, 0); E(ldr_imm, 0, 0, 0xC); E(movs_imm, 1, 0); E(bl, PARAM_GET); E(ldrb_imm, 0, 0, 0)
        E(cmp_imm, 0, 0); E(b_cond, "pa_x", "ne")                                                  # Shift: a silent choice
        imm32(0, TRANSPORT); E(movs_imm, 1, 0); E(bl, PARAM_GET); E(ldrb_imm, 0, 0, 0); E(cmp_imm, 0, 0); E(b_cond, "pa_g", "eq")
        imm32(0, TRANSPORT); E(movs_imm, 1, 1); E(bl, PARAM_GET); E(ldrb_imm, 0, 0, 0); E(cmp_imm, 0, 0); E(b_cond, "pa_x", "ne")  # recording
        a.label("pa_g")
        E(strb_imm, 4, 5, O_ATRK); E(ldr_sp, 1, 4); E(strb_imm, 1, 5, O_APAD)
        imm32(1, KEYBOARD); E(ldr_imm, 1, 1, 0x10); E(movs_imm, 0, 0); E(cbz, "pa_r", 1)
        E(ldrb_imm, 0, 1, 0); E(cmp_imm, 0, 11); E(b_cond, "pa_r", "ls"); E(movs_imm, 0, 0)
        a.label("pa_r"); E(adds_imm8, 0, AUD_BASE); E(strb_imm, 0, 5, O_ANOTE)
        imm32(1, HAL_TICK); E(ldr_imm, 1, 1, 0); E(str_imm, 1, 5, O_ATIME)
        E(movs_imm, 0, 1); E(strb_imm, 0, 5, O_AST)
        a.label("pa_x")
    E(pop_list, [0, 1, 2, 4, 5], pc=True)
    a.label("pp_f"); E(raw, popw([0, 1, 2, 4, 5], lr=True)); E(b_w, PAD_PRESS)

    # ---- c_pcbtn (controller slot 2: r0 = ctrl, r1 = button)
    a.label("c_pcbtn")
    E(push_list, [0, 1, 3, 4, 5, 6, 7], lr=True)
    E(mov_reg, 4, 0); E(mov_reg, 5, 1)
    E(bl, "c_stok"); E(mov_reg, 6, 0)
    E(ldr_imm, 0, 4, 0xC); E(movs_imm, 1, 0); E(bl, PARAM_GET); E(ldrb_imm, 7, 0, 0)          # r7 = Shift
    E(ldrb_imm, 0, 6, O_OPEN); E(cmp_imm, 0, 0); E(b_cond, "pb_open", "ne")
    # closed: Shift + Preset with a MIDI track's sub-view, not in Setup, opens it
    E(cmp_imm, 5, BTN_PRESET); E(b_cond, "pb_f", "ne"); E(cmp_imm, 7, 0); E(b_cond, "pb_f", "eq")
    E(ldr_imm, 0, 4, 0x14); E(movs_imm, 1, 0); E(bl, PARAM_GET); E(ldrb_imm, 0, 0, 0); E(cmp_imm, 0, MODE_SETUP); E(b_cond, "pb_f", "eq")
    E(ldrb_w, 0, 4, SUBVIEW); E(subs_imm8, 0, MIDI_SV0); E(cmp_imm, 0, MIDI_SV_N - 1); E(b_cond, "pb_f", "hi")
    E(movs_imm, 1, 0); E(cmp_imm, 0, MIDI2_SV); E(b_cond, "pb_t", "lo"); E(movs_imm, 1, 1)
    a.label("pb_t"); E(strb_imm, 1, 6, O_TRACK)
    E(mov_reg, 0, 1); E(bl, "c_pcget"); E(cmp_imm, 0, 0); E(b_cond, "pb_p", "eq"); E(subs_imm8, 0, 1); E(lsrs_imm, 0, 0, 5)
    a.label("pb_p"); E(strb_imm, 0, 6, O_PAGE)
    E(movs_imm, 0, 1); E(strb_imm, 0, 6, O_OPEN); E(b, "pb_take")
    # open
    a.label("pb_open")
    E(cmp_imm, 5, BTN_OCT_DN); E(b_cond, "pb_u", "ne")
    E(ldrb_imm, 0, 6, O_PAGE); E(cmp_imm, 0, 0); E(b_cond, "pb_take", "eq"); E(subs_imm8, 0, 1); E(strb_imm, 0, 6, O_PAGE); E(b, "pb_take")
    a.label("pb_u"); E(cmp_imm, 5, BTN_OCT_UP); E(b_cond, "pb_c", "ne")
    E(ldrb_imm, 0, 6, O_PAGE); E(cmp_imm, 0, PAGES - 1); E(b_cond, "pb_take", "hs"); E(adds_imm8, 0, 1); E(strb_imm, 0, 6, O_PAGE); E(b, "pb_take")
    a.label("pb_c"); E(cmp_imm, 5, BTN_CLEAR); E(b_cond, "pb_s", "ne")
    E(ldrb_imm, 0, 6, O_TRACK); E(movs_imm, 1, 0); E(bl, "c_pcput")
    if AUDITION: E(bl, "c_aoff")
    E(b, "pb_take")
    a.label("pb_s"); E(cmp_imm, 5, BTN_PRESET); E(b_cond, "pb_k", "ne"); E(cmp_imm, 7, 0); E(b_cond, "pb_cl", "eq")
    E(movs_imm, 0, 0); E(strb_imm, 0, 6, O_OPEN); E(b, "pb_take")                            # Shift + Preset again: closed
    a.label("pb_k")
    for keep in (BTN_SHIFT, BTN_PLAY, BTN_RECORD):                                               # pass through, the view stays
        E(cmp_imm, 5, keep); E(b_cond, "pb_f", "eq")
    a.label("pb_cl"); E(movs_imm, 0, 0); E(strb_imm, 0, 6, O_OPEN)                              # any other button: closed, then its stock work
    a.label("pb_f"); E(raw, popw([0, 1, 3, 4, 5, 6, 7], lr=True)); E(b_w, BTN_PRESS)
    a.label("pb_take")                                                                           # taken: its release is taken too
    E(ldr_imm, 0, 6, O_TAKEN); E(movs_imm, 1, 1); E(lsls_reg, 1, 5); E(orrs_reg, 0, 1); E(str_imm, 0, 6, O_TAKEN)
    E(pop_list, [0, 1, 3, 4, 5, 6, 7], pc=True)

    # ---- c_pcrel (controller slot 3: r0 = ctrl, r1 = button): the release of a press the view took is taken
    a.label("c_pcrel")
    E(push_list, [0, 1, 4], lr=True)
    E(mov_reg, 4, 1); E(bl, "c_stok")
    E(ldr_imm, 1, 0, O_TAKEN); E(movs_imm, 2, 1); E(lsls_reg, 2, 4); E(tst_reg, 1, 2); E(b_cond, "pr_f", "eq")
    E(bics_reg, 1, 2); E(str_imm, 1, 0, O_TAKEN); E(pop_list, [0, 1, 4], pc=True)
    a.label("pr_f"); E(raw, popw([0, 1, 4], lr=True)); E(b_w, BTN_RELEASE)

    # ---- c_pcled (in place of the two calls of the LED task: r0 = ctrl, r1 = frame): the stock's frame, then the view on top of it
    a.label("c_pcled")
    E(push_list, [0, 1, 3, 4, 5, 6, 7], lr=True)
    E(bl, LED_TASK)
    if AUDITION: E(bl, "c_aud")
    E(bl, "c_stok"); E(mov_reg, 6, 0)
    E(ldrb_imm, 0, 6, O_OPEN); E(cmp_imm, 0, 0); E(b_cond, "pl_x", "eq")
    E(ldr_sp, 0, 0); E(ldrb_w, 0, 0, SUBVIEW); E(subs_imm8, 0, MIDI_SV0); E(cmp_imm, 0, MIDI_SV_N - 1); E(b_cond, "pl_cl", "hi")   # no MIDI track: closed
    E(ldrb_imm, 0, 6, O_TRACK); E(bl, "c_pcget"); E(mov_reg, 7, 0)                              # r7 = the program + 1 (0 Off)
    E(ldrb_imm, 5, 6, O_PAGE)
    imm32(4, COL_PAGE[0] | COL_PAGE[1] << 8 | COL_PAGE[2] << 16 | COL_PAGE[3] << 24)
    E(lsls_imm, 0, 5, 3); E(lsrs_reg, 4, 0); E(movs_imm, 0, 0xFF); E(ands_reg, 4, 0)           # r4 = the page's colour
    E(ldr_sp, 1, 4); E(lsls_imm, 2, 5, 5); E(adds_imm8, 2, 1); E(movs_imm, 0, 0)                # r1 = the frame, r2 = page × 32 + 1
    a.label("pl_l")
    E(adds_reg, 3, 2, 0); E(cmp_reg, 3, 7); E(mov_reg, 3, 4); E(b_cond, "pl_w", "ne"); E(movs_imm, 3, COL_SEL)
    a.label("pl_w"); E(strh_imm, 3, 1, 0); E(adds_imm8, 1, 2); E(adds_imm8, 0, 1); E(cmp_imm, 0, 32); E(b_cond, "pl_l", "lo")
    E(ldr_sp, 1, 4)
    E(movs_imm, 3, 0); E(cmp_imm, 5, 0); E(b_cond, "pl_d", "eq"); E(movs_imm, 3, COL_ON)
    a.label("pl_d"); E(strh_w_imm, 3, 1, 2 * LED_OCT_DN)
    E(movs_imm, 3, 0); E(cmp_imm, 5, PAGES - 1); E(b_cond, "pl_u", "hs"); E(movs_imm, 3, COL_ON)
    a.label("pl_u"); E(strh_w_imm, 3, 1, 2 * LED_OCT_UP)
    E(movs_imm, 3, COL_VIEW); E(strh_w_imm, 3, 1, 2 * LED_PRESET)
    E(movs_imm, 3, COL_DIM); E(cmp_imm, 7, 0); E(b_cond, "pl_c", "eq"); E(movs_imm, 3, COL_ON)
    a.label("pl_c"); E(strh_w_imm, 3, 1, 2 * LED_CLEAR)
    a.label("pl_x"); E(pop_list, [0, 1, 3, 4, 5, 6, 7], pc=True)
    a.label("pl_cl"); E(movs_imm, 0, 0); E(strb_imm, 0, 6, O_OPEN); E(b, "pl_x")
    return a.assemble()


def install(img, report, base_addr):
    """Append the code at base_addr; hook the apply's entry, controller slots 0 / 2 / 3 and the two LED task calls."""
    import ct_fw
    BASE = ct_fw.APP_BASE
    u32 = lambda a: struct.unpack_from("<I", img, a - BASE)[0]
    at = lambda a, n=4: bytes(img[a - BASE:a - BASE + n])
    assert at(APPLY) == APPLY_OLD, "projpc: the apply's entry"
    assert [u32(CTRL_VT + 4 * s) for s in (0, 2, 3)] == [PAD_PRESS | 1, BTN_PRESS | 1, BTN_RELEASE | 1], "projpc: the controller's vtable"
    for c in LED_CALLS:
        assert at(c) == bl(c, LED_TASK), f"projpc: LED task call {c:#x}"
    code, labels = arm_code(base_addr)
    img += bytes([0xFF]) * (base_addr - BASE - len(img)) + code
    while len(img) % 4:
        img += bytes([0xFF])
    assert len(img) <= 0x70000
    img[APPLY - BASE:APPLY - BASE + 4] = b_w(APPLY, labels["c_ppapply"])
    for s, lab in ((0, "c_pcpad"), (2, "c_pcbtn"), (3, "c_pcrel")):
        struct.pack_into("<I", img, CTRL_VT + 4 * s - BASE, labels[lab] | 1)
    if AUDITION:
        assert u32(CTRL_VT + 4) == PAD_RELEASE | 1, "projpc: controller slot 1"
        struct.pack_into("<I", img, CTRL_VT + 4 - BASE, labels["c_pcprel"] | 1)
    for c in LED_CALLS:
        img[c - BASE:c - BASE + 4] = bl(c, labels["c_pcled"])
    return labels, code
