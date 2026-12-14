"""MIDI Extension 1.0 / 1.1 ARM tests (Unicorn over the live RAM dump; the stock's own routes where emulation allows them).

    python tools/emu_projpc.py build/me1.0/circuittracks-4486-ME1_0.bin build/me1.0/manifest.json
    python tools/emu_projpc.py build/me1.1/circuittracks-4486-ME1_1.bin build/me1.1/manifest.json   (+ section I)

  A  storage: the dump's project (tail all 0) = Off / Off; legacy garbage = Off; put / get of program 0 and 127; one bad byte = Off; the check byte.
  B  activation: the stock's load-done handler 0x0802FD5C (the route of immediate, queued and MIDI-requested changes) run until the apply's first
     stock instruction: the program changes come out there, MIDI 1 then MIDI 2, once each, on the tracks' current channels; Off = nothing;
     only one track; both tracks on one channel; PGM Tx off = nothing; an invalid project file = the defaults clear the block = nothing.
  C  new / cleared / empty project: the stock defaults 0x0802F5BC zero the whole tail (so the block): Off without code of ours.
  D  the save preparation 0x0802F63C (used by save and save-to-another-slot) keeps the block.
  E  the view, through the controller's vtable: Shift + Preset opens it only on a MIDI track (not Synth 1, a drum, the Mixer); pads set and send
     (audition), pages with Octave, Clear = Off, the taken buttons' releases are taken, Shift + Preset closes it, another button closes it and
     reaches the stock; with the view closed the pads reach the stock; the LED frame (pads, page colour, chosen program, Octave, Preset, Clear);
     the view closes when the shown track is no longer a MIDI track.
  F  normal MIDI: a MIDI 1 note through the transmitter (0x08029EFE) and a CC still come out as in the stock.
  G  MIDI Merge (midithru): the cycle Thru -> Out 2 -> Merge -> Filter, the unit's program change reaches port 2 in Out 2 / Merge, not in Filter;
     the settings save mask keeps bits 30 / 31.
  H  static: the bytes that differ from the official image are only the hooks and the appended code.
  I  (ME1.1, projpc.use_audition) the audition note: 50 ms after the PC (the LED task), note 48 + the scale root, velocity 100, on the track's
     channel; off at the pad release, at the next pad, at Clear and when the view closes; a release before 50 ms = no note; Shift = silent;
     recording = silent, playing = a note; Note Tx off = no note; MIDI 2 on its channel; the pads the view took have their release taken.
"""
from __future__ import annotations
import gc
import json
import struct
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_PC, UC_ARM_REG_LR
sys.path.insert(0, str(Path(__file__).resolve().parent))
from emu_sc05 import E, TX, STOP  # noqa: E402
import projpc as P  # noqa: E402
import midithru as T  # noqa: E402
import setmask as SMK  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MGR = 0x20040B10
LOAD_DONE = 0x0802FD5C
SAVE_PREP = 0x0802F63C
FRAME = 0x2006E400

fails = 0


def check(c, m):
    global fails
    print(("ok  : " if c else "FAIL: ") + m)
    fails += 0 if c else 1


class EP(E):
    """E with extra stop addresses (the apply's first stock instruction); 0x08029A00 (an SPI transfer to the DSP that never ends in
    emulation, the defaults' last call) returns at once."""
    def __init__(self, image, stops=()):
        super().__init__(image)
        self.stubs[0x08029A00] = "dsp_resend"
        self.stops = set(stops)
        self.uc.hook_add(UC_HOOK_CODE, self._stop)

    def _stop(self, uc, a, s, d):
        if a in self.stops:
            uc.emu_stop()

    def rec(self): return self.r32(P.SM + P.REC)
    def blk(self): return self.rec() + P.blk_off()
    def block(self): return bytes(self.uc.mem_read(self.blk(), P.BLK_LEN))
    def put_block(self, data): self.uc.mem_write(self.blk(), bytes(data))
    def r0(self): return self.uc.reg_read(UC_ARM_REG_R0)
    def ext(self): return [x[1] for x in self.ev if x[0] == "ext"]

    def get(self, lab, t):
        self.call(self.L[lab], t); return self.r0()

    def pgm_tx(self, on):
        f = self.r8(TX + 0x18); self.uc.mem_write(TX + 0x18, bytes([f | 4 if on else f & ~4]))


def mk_block(m1, m2, r5=0, r6=0):
    b = bytearray([P.MAGIC0, P.MAGIC1, P.VERSION, m1, m2, r5, r6, 0])
    b[7] = (sum(b[:7]) & 0xFF) ^ P.CHECK_XOR
    return bytes(b)


def pc(ch, prog): return f"{0xC0 | ch:02x}{prog:02x}00"


def main(img, man):
    rep = man["report"]
    L = {k: int(v, 16) for k, v in rep["projpc"]["labels"].items()}
    AUD = "c_pcprel" in L
    if AUD:
        P.use_audition()

    def new(stops=()):
        gc.collect()
        e = EP(img, stops); e.L = L; return e

    # ---------------------------------------------------------------- A storage
    e = new()
    check(set(bytes(e.uc.mem_read(e.rec() + P.TAIL, 1000))) == {0}, "A: the dump's project tail is all 0 (a stock project)")
    check(e.get("c_pcget", 0) == 0 and e.get("c_pcget", 1) == 0, "A: a stock project = MIDI 1 Off, MIDI 2 Off")
    import random
    rnd = random.Random(7)
    bad = 0
    for _ in range(200):
        e.put_block(bytes(rnd.randrange(256) for _ in range(8)))
        bad += e.get("c_pcget", 0) != 0 or e.get("c_pcget", 1) != 0
    check(bad == 0, "A: 200 random tails (as the Shadow Child pack's garbage) = Off")
    e.put_block(bytes(8))
    e.call(L["c_pcput"], 0, 1); e.call(L["c_pcput"], 1, 128)
    check(e.block() == mk_block(1, 128), f"A: put MIDI 1 = program 0, MIDI 2 = program 127 -> block {e.block().hex()}")
    check(e.get("c_pcget", 0) == 1 and e.get("c_pcget", 1) == 128, "A: get gives them back")
    e.call(L["c_pcput"], 0, 0)
    check(e.get("c_pcget", 0) == 0 and e.get("c_pcget", 1) == 128 and e.block() == mk_block(0, 128), "A: Off for MIDI 1 keeps MIDI 2")
    for i in range(8):
        b = bytearray(mk_block(5, 6)); b[i] ^= 0x10; e.put_block(b)
        check(e.get("c_pcget", 0) == 0 and e.get("c_pcget", 1) == 0, f"A: byte {i} changed = the block does not check = Off")
    e.put_block(mk_block(129, 1))
    check(e.get("c_pcget", 1) == 0, "A: a value over 128 = the block does not check = Off")
    e.put_block(mk_block(3, 4, 9, 9))
    check(e.get("c_pcget", 0) == 3, "A: the reserved bytes are inside the check but free (a later version can use them)")
    del e

    # ---------------------------------------------------------------- B activation through the load-done handler
    def activate(block, chans=(2, 3), tx=True, valid=True):
        e = new(stops=[P.APPLY + 4])
        e.put_block(block)
        e.set_tx_chan(2, chans[0]); e.set_tx_chan(3, chans[1]); e.pgm_tx(tx)
        if not valid:
            e.uc.mem_write(e.rec() + 4, b"\0\0\0\0")                     # the header word the handler checks: not a project file
        e.ev.clear()
        e.call(LOAD_DONE, P.SM, maxins=20_000_000)
        pc_ = e.uc.reg_read(UC_ARM_REG_PC)
        out = e.ext(); blk = e.block()
        del e
        return pc_, out, blk

    pc_, out, _ = activate(mk_block(25, 79))
    check(pc_ == P.APPLY + 4, f"B: the load-done handler reaches the apply (stopped at {pc_:#x})")
    check(out == [pc(2, 24), pc(3, 78)], f"B: project with MIDI 1 = 24, MIDI 2 = 78 -> {out}")
    _, out, _ = activate(mk_block(1, 128))
    check(out == [pc(2, 0), pc(3, 127)], f"B: programs 0 and 127 -> {out}")
    _, out, _ = activate(mk_block(0, 103))
    check(out == [pc(3, 102)], f"B: MIDI 1 Off, MIDI 2 = 102 -> {out}")
    _, out, _ = activate(mk_block(13, 0))
    check(out == [pc(2, 12)], f"B: only MIDI 1 = 12 -> {out}")
    _, out, _ = activate(bytes(8))
    check(out == [], f"B: a stock project (both Off) -> {out}")
    _, out, _ = activate(mk_block(25, 79), chans=(9, 15))
    check(out == [pc(9, 24), pc(15, 78)], f"B: custom channels (MIDI 1 = ch 10, MIDI 2 = ch 16) -> {out}")
    _, out, _ = activate(mk_block(25, 79), chans=(4, 4))
    check(out == [pc(4, 24), pc(4, 78)], f"B: both tracks on ch 5: both sent, MIDI 1 first -> {out}")
    _, out, _ = activate(mk_block(25, 79), tx=False)
    check(out == [], f"B: PGM Tx off -> {out}")
    pc_, out, blk = activate(mk_block(25, 79), valid=False)
    check(pc_ == P.APPLY + 4 and out == [] and blk == bytes(8), f"B: an invalid / empty project file: defaults, the block cleared, nothing sent -> {out}")

    # ---------------------------------------------------------------- C new project defaults
    e = new()
    e.uc.mem_write(e.rec() + P.TAIL, bytes(range(256)) * 3 + bytes(232)); e.put_block(mk_block(10, 20))
    e.call(P.DEFAULTS, P.SM, maxins=20_000_000)
    t1 = bytes(e.uc.mem_read(e.rec() + P.TAIL, 1000))
    check(t1 == bytes(1000) and e.get("c_pcget", 0) == 0 and e.get("c_pcget", 1) == 0,
          "C: the stock's new-project defaults zero the whole tail: a new / cleared project = Off")
    del e

    # ---------------------------------------------------------------- D save preparation keeps the block
    e = new()
    e.put_block(mk_block(42, 43))
    e.call(SAVE_PREP, P.SM, maxins=20_000_000)
    check(e.block() == mk_block(42, 43), "D: the stock's save preparation (blobs into the record) keeps the block")
    del e

    # ---------------------------------------------------------------- E the view
    e = new()
    VT = e.r32(MGR)
    def press(b): e.call(e.r32(VT + 8) & ~1, MGR, b, maxins=5_000_000)
    def release(b): e.call(e.r32(VT + 12) & ~1, MGR, b, maxins=5_000_000)
    def tap(b): press(b); release(b)
    def pad(p): e.call(e.r32(VT) & ~1, MGR, p, 100, maxins=5_000_000); e.call(e.r32(VT + 4) & ~1, MGR, p, maxins=5_000_000)
    def shift_preset(): press(P.BTN_SHIFT); press(P.BTN_PRESET); release(P.BTN_PRESET); release(P.BTN_SHIFT)
    def is_open(): return e.r32(P.ST) == P.ST_MAGIC and e.r8(P.ST + P.O_OPEN) == 1
    def frame():
        e.uc.mem_write(FRAME, bytes(138)); e.call(L["c_pcled"], MGR, FRAME, maxins=5_000_000)
        return list(struct.unpack("<69H", bytes(e.uc.mem_read(FRAME, 138))))
    def sub(): return e.r8(MGR + P.SUBVIEW)
    e.uc.mem_write(P.ST, bytes(24)); e.put_block(bytes(8)); e.pgm_tx(True)
    for btn, name in ((0, "Synth 1"), (4, "Drum 1"), (14, "Mixer")):
        tap(btn); shift_preset()
        check(not is_open(), f"E: Shift + Preset on {name} (sub-view {sub()}) does not open the view")
    tap(2); shift_preset()
    check(is_open() and e.r8(P.ST + P.O_TRACK) == 0 and e.r8(P.ST + P.O_PAGE) == 0, f"E: Shift + Preset on MIDI 1 (sub-view {sub()}) opens it, track MIDI 1, page 1")
    check(e.r32(P.ST + P.O_TAKEN) == 0, "E: the Preset release was taken with its press (nothing left marked)")
    fr = frame()
    check(fr[:32] == [P.COL_PAGE[0]] * 32 and fr[P.LED_PRESET] == P.COL_VIEW and fr[P.LED_OCT_DN] == 0 and fr[P.LED_OCT_UP] == P.COL_ON
          and fr[P.LED_CLEAR] == P.COL_DIM, f"E: LEDs page 1, Off: pads {fr[0]:#x}, Preset {fr[40]:#x}, Oct ▼ {fr[51]:#x} ▲ {fr[52]:#x}, Clear {fr[55]:#x}")
    e.ev.clear(); held0 = e.r32(MGR + 0x84)
    pad(4)
    check(e.ext() == [pc(2, 4)] and e.get("c_pcget", 0) == 5, f"E: pad 5 on page 1 = program 4, stored and sent at once {e.ext()}")
    check(e.r32(MGR + 0x84) == held0, "E: the pad did not reach the stock (no held-pad bit)")
    tap(P.BTN_OCT_UP); tap(P.BTN_OCT_UP); tap(P.BTN_OCT_UP); tap(P.BTN_OCT_UP)
    check(e.r8(P.ST + P.O_PAGE) == 3, "E: Octave ▲ four times = page 4 (stops there)")
    e.ev.clear(); pad(31)
    check(e.ext() == [pc(2, 127)] and e.get("c_pcget", 0) == 128, f"E: pad 32 on page 4 = program 127 {e.ext()}")
    fr = frame()
    check(fr[31] == P.COL_SEL and fr[0] == P.COL_PAGE[3] and fr[P.LED_OCT_UP] == 0 and fr[P.LED_OCT_DN] == P.COL_ON and fr[P.LED_CLEAR] == P.COL_ON,
          f"E: LEDs page 4: chosen pad green {fr[31]:#x}, others {fr[0]:#x}, Oct ▲ off, Oct ▼ on, Clear bright")
    tap(P.BTN_OCT_DN); tap(P.BTN_OCT_DN)
    check(e.r8(P.ST + P.O_PAGE) == 1 and frame()[0] == P.COL_PAGE[1], "E: Octave ▼ twice = page 2, its colour")
    e.ev.clear(); tap(P.BTN_CLEAR)
    check(e.get("c_pcget", 0) == 0 and e.ext() == [] and is_open(), "E: Clear = MIDI 1 Off, nothing sent, the view stays")
    check(e.r32(P.ST + P.O_TAKEN) == 0, "E: the taken buttons' releases were taken")
    press(P.BTN_PLAY); release(P.BTN_PLAY)
    check(is_open(), "E: Play passes through, the view stays")
    shift_preset()
    check(not is_open(), "E: Shift + Preset again closes it")
    held0 = e.r32(MGR + 0x84)
    e.call(e.r32(VT) & ~1, MGR, 6, 100, maxins=5_000_000)
    check(e.r32(MGR + 0x84) & (1 << 6), "E: closed: a pad reaches the stock again")
    e.call(e.r32(VT + 4) & ~1, MGR, 6, maxins=5_000_000)
    tap(3); shift_preset()
    check(is_open() and e.r8(P.ST + P.O_TRACK) == 1, f"E: Shift + Preset on MIDI 2 (sub-view {sub()}) opens it for MIDI 2")
    e.ev.clear(); pad(0)
    check(e.ext() == [pc(3, 0)] and e.get("c_pcget", 1) == 1 and e.get("c_pcget", 0) == 0, f"E: MIDI 2 pad 1 = program 0, MIDI 1 still Off {e.ext()}")
    s0 = sub(); tap(9)
    check(not is_open() and sub() != s0, f"E: Note closes it and reaches the stock (sub-view {s0} -> {sub()})")
    tap(3); shift_preset(); check(is_open() and e.r8(P.ST + P.O_PAGE) == 0, "E: opening again starts on the page of the stored program")
    e.call(L["c_pcput"], 1, 70); press(P.BTN_SHIFT); press(P.BTN_PRESET); release(P.BTN_PRESET); release(P.BTN_SHIFT)
    tap(3); shift_preset(); check(e.r8(P.ST + P.O_PAGE) == 2, "E: program 69 stored -> the view opens on page 3")
    e.w32(MGR + 0x6C, 0x200447D4); e.uc.mem_write(MGR + P.SUBVIEW, bytes([69])); frame()
    check(not is_open(), "E: the shown track is no longer MIDI (Mixer): the LED task closes the view")
    e.w32(P.ST, 0x12345678); e.uc.mem_write(P.ST + P.O_OPEN, b"\x01")
    frame(); check(not is_open(), "E: RAM without the signature (power-up garbage) = closed")
    del e

    # ---------------------------------------------------------------- I the audition note (ME1.1)
    if AUD:
        e = new()
        VT = e.r32(MGR)
        def press(b): e.call(e.r32(VT + 8) & ~1, MGR, b, maxins=5_000_000)
        def release(b): e.call(e.r32(VT + 12) & ~1, MGR, b, maxins=5_000_000)
        def tap(b): press(b); release(b)
        def pdown(p): e.call(e.r32(VT) & ~1, MGR, p, 100, maxins=5_000_000)
        def pup(p): e.call(e.r32(VT + 4) & ~1, MGR, p, maxins=5_000_000)
        def shift_preset(): press(P.BTN_SHIFT); press(P.BTN_PRESET); release(P.BTN_PRESET); release(P.BTN_SHIFT)
        def frame(ms):
            e.w32(P.HAL_TICK, ms); e.uc.mem_write(FRAME, bytes(138)); e.call(L["c_pcled"], MGR, FRAME, maxins=5_000_000)
        def ast(): return e.r8(P.ST + P.O_AST)
        def setp(store, k, v):
            for f in (0x080354FA, 0x0803542C):
                e.call(f, store, k); e.uc.mem_write(e.r0(), bytes([v]))
        root = e.r32(P.KEYBOARD + 0x10)
        def note(ch, n, v): return f"{0x90 | ch:02x}{n:02x}{v:02x}"
        e.uc.mem_write(P.ST, bytes(24)); e.put_block(bytes(8)); e.pgm_tx(True); e.uc.mem_write(root, b"\0")
        tap(2); shift_preset()
        e.w32(P.HAL_TICK, 1000); e.ev.clear(); pdown(4)
        check(e.ext() == [pc(2, 4)] and ast() == 1, f"I: pad 5 held: the PC at once, the note waits {e.ext()}")
        e.ev.clear(); frame(1049)
        check(e.ext() == [] and ast() == 1, f"I: 49 ms later: no note yet {e.ext()}")
        frame(1050)
        on = e.ext()
        check(on == [note(2, 48, 100)] and ast() == 2, f"I: 50 ms after the PC: note 48 (root C), velocity 100, MIDI 1's channel {on}")
        e.ev.clear(); held0 = e.r32(MGR + 0x84); pup(4)
        off = e.ext()
        check(len(off) == 1 and off[0][2:4] == "30" and off[0][:2] in ("82", "92") and ast() == 0, f"I: the pad released: the note off {off}")
        check(e.r32(MGR + 0x84) == held0 and e.r32(P.ST + P.O_PTAKEN) == 0, "I: the pad's release was taken (the stock never saw the pad)")
        e.uc.mem_write(root, b"\x02"); e.w32(P.HAL_TICK, 2000); pdown(5); e.ev.clear(); frame(2060)
        check(e.ext() == [note(2, 50, 100)], f"I: scale root D: the note is 50 {e.ext()}")
        e.ev.clear(); e.w32(P.HAL_TICK, 2100); pdown(6)
        check(len(e.ext()) == 2 and e.ext()[0][2:4] == "32" and e.ext()[0][:2] == "82" and e.ext()[1] == pc(2, 6) and ast() == 1,
              f"I: another pad while one sounds: its note off first, then the new PC {e.ext()}")
        pup(5); pup(6); e.ev.clear(); frame(2300)
        check(e.ext() == [] and ast() == 0, f"I: both released (the second before 50 ms): no note at all {e.ext()}")
        e.uc.mem_write(root, b"\0")
        e.ev.clear(); press(P.BTN_SHIFT); e.w32(P.HAL_TICK, 3000); pdown(7); release(P.BTN_SHIFT); frame(3100); pup(7)
        check(e.ext() == [pc(2, 7)], f"I: Shift + pad: the PC only, a silent choice {e.ext()}")
        setp(P.TRANSPORT, 0, 1); setp(P.TRANSPORT, 1, 1)
        e.ev.clear(); e.w32(P.HAL_TICK, 4000); pdown(8); frame(4100); pup(8)
        check(e.ext() == [pc(2, 8)], f"I: recording: the PC only {e.ext()}")
        setp(P.TRANSPORT, 1, 0)
        e.ev.clear(); e.w32(P.HAL_TICK, 5000); pdown(9); frame(5100)
        check(e.ext() == [pc(2, 9), note(2, 48, 100)], f"I: playing, not recording: the PC and the note {e.ext()}")
        e.ev.clear(); tap(P.BTN_CLEAR)
        check(len(e.ext()) == 1 and e.ext()[0][2:4] == "30" and ast() == 0, f"I: Clear while it sounds: Off and the note off {e.ext()}")
        pup(9); setp(P.TRANSPORT, 0, 0)
        e.ev.clear(); e.w32(P.HAL_TICK, 6000); pdown(10); frame(6100); shift_preset()
        e.ev.clear(); frame(6110)
        check(len(e.ext()) == 1 and e.ext()[0][2:4] == "30" and ast() == 0, f"I: the view closed while it sounds: the next LED frame sends the note off {e.ext()}")
        held0 = e.r32(MGR + 0x84); pup(10)
        check(e.r32(MGR + 0x84) == held0 and e.r32(P.ST + P.O_PTAKEN) == 0, "I: a pad taken before the view closed: its release still taken")
        e.call(e.r32(VT) & ~1, MGR, 6, 100, maxins=5_000_000)
        ok = e.r32(MGR + 0x84) & (1 << 6); pup(6)
        check(ok and not e.r32(MGR + 0x84) & (1 << 6), "I: view closed: a pad's press and release reach the stock")
        f = e.r8(TX + 0x18); e.uc.mem_write(TX + 0x18, bytes([f & ~1]))
        tap(2); shift_preset(); e.ev.clear(); e.w32(P.HAL_TICK, 7000); pdown(11); frame(7100); pup(11)
        check(e.ext() == [pc(2, 11)], f"I: Note Tx off: the PC, no note (the transmitter's own rule) {e.ext()}")
        e.uc.mem_write(TX + 0x18, bytes([f]))
        tap(3); shift_preset(); e.ev.clear(); e.w32(P.HAL_TICK, 8000); pdown(12); frame(8100)
        check(e.ext() == [pc(3, 12), note(3, 48, 100)], f"I: MIDI 2: PC and note on its channel {e.ext()}")
        pup(12)
        del e

    # ---------------------------------------------------------------- F normal MIDI
    e = new(); e.ev.clear()
    e.call(0x08029EFE, TX, 2, 60, 100); e.call(0x08029F2A, TX, 2, 60, 0)
    check(e.ext()[:1] == ["923c64"], f"F: a MIDI 1 note still comes out on its channel {e.ext()}")
    del e

    # ---------------------------------------------------------------- G MIDI Merge
    import emu_sc38_3 as M
    e = new()
    st = e.r32(e.r32(e.r32(T.CTX_PTR)) + 0x54)
    R = e.r32(T.ROUTER_PTR); ports = [e.r32(e.r32(R + 0x14) + 4 * i) for i in range(3)]
    e.uc.mem_write(M.SETUP + 0x24, b"\x01"); e.w32(MGR + 0x6C, M.SETUP)
    sends = M.hook_sends(e, ports)
    seen = []
    for _ in range(5):
        m = M.mode(e, st); seen.append(m)
        sends.clear(); e.uc.mem_write(0x2006E000, bytes([0xC2, 24, 0])); e.call(M.ROUTE, R, P.PORTS, 0x2006E000, maxins=5_000_000)
        got = sorted({x[0] for x in sends})
        check(got == ([0, 1] if m == "Filter" else [0, 1, 2]), f"G: {m}: a program change of the unit goes to ports {got}")
        M.press(e, 24)
    check(seen == ["Thru", "Out 2", "Merge", "Filter", "Thru"], f"G: Duplicate in Advanced Setup cycles {seen}")
    e.call(int(rep["setmask"]["labels"]["c_m1"], 16), 0, 0, 0xFFFFFFFF); mk = e.uc.reg_read(UC_ARM_REG_R1)
    check(mk == SMK.SAVE_MASK, f"G: the settings save mask keeps bits 0-18, 30, 31 ({mk:#x})")
    del e

    # ---------------------------------------------------------------- H static
    stock = (ROOT / "stock/circuittracks-firmware-4486-STOCK.bin").read_bytes()
    BASE = 0x08010000
    diff = [i for i in range(len(stock)) if img[i] != stock[i]]
    import ct_fw  # noqa: F401
    allowed = set(range(0x1E8, 0x1E8 + 6))
    for a, n in [(P.APPLY, 4), (P.CTRL_VT, 4), (P.CTRL_VT + 8, 8)] + ([(P.CTRL_VT + 4, 4)] if AUD else []) + [(c, 4) for c in P.LED_CALLS] + \
                [(SMK.SAVE_M1, 4), (SMK.SAVE_M2, 4), (T.POST_CALL, 4), (T.PORT_VT + 8, 4), (T.BTN_TOGGLE, 10), (T.LED_CODE, 20)]:
        allowed |= set(range(a - BASE, a - BASE + n))
    extra = [hex(BASE + i) for i in diff if i not in allowed]
    check(not extra, f"H: the official image changed only at the hooks and the marker ({len(diff)} bytes; others: {extra[:8]})")
    check(len(img) > len(stock) and len(img) <= 0x70000, f"H: the code is appended after the official image ({len(img) - len(stock)} B)")

    print(f"MIDI Extension {'1.1' if AUD else '1.0'} ARM RESULT:", "ALL PASS" if fails == 0 else f"{fails} FAILURES")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main(Path(sys.argv[1]).read_bytes(), json.loads(Path(sys.argv[2]).read_text())) else 0)
