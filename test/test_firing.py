"""Emulation tests of the firing path, Leica version (Unicorn, no hardware). Without an argument the parts run side by side; test_firing.py PART runs one. Time is estimated from the instruction count, so it is good to about 30 %."""
import os, sys, io, contextlib
PARTS = ("chip", "burst", "limit", "edge", "heat", "status", "both", "m7", "gpt")
if len(sys.argv) < 2:
    import subprocess
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in PARTS]
    out = [q.communicate()[0] for q in ps]; print("".join(out)); n = sum(l.startswith("PASS") for o in out for l in o.splitlines()); f = [x for x, q in zip(PARTS, ps) if q.returncode]
    print(f"{n} checks passed, " + ("ALL PASS" if not f else "FAILED in " + ", ".join(f))); sys.exit(bool(f))
def part(x): return x == sys.argv[1]
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('M6MODE', '0x364D5F4E')                     # the mode picked on the flash: M6
from patched import L as bt
from unicorn import *
from unicorn.arm_const import *
with contextlib.redirect_stdout(io.StringIO()): STOCK, NEW, _, SA, SM = bt.build()
R = UC_ARM_REG_R0; bad = 0
def ok(c, t):
    global bad; bad += not c; print(("PASS  " if c else "FAIL  ") + t)

class Chip:
    def __init__(s, img, kind):
        s.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS); s.kind = kind; s.mhz, s.cpi = (16, 1.6) if kind == "aux" else (168, 1.4)
        u.mem_map(0x08000000, 0x100000); u.mem_map(0x20000000, 0x20000); u.mem_map(0x40000000, 0x40000); u.mem_map(0x48000000, 0x2000); u.mem_map(0xE000E000, 0x1000)
        if kind == "aux": u.mem_write(bt.AUX_RUN, img[bt.AUX_FILE:bt.AUX_FILE + 0x8000])
        else: u.mem_write(bt.MAIN_RUN, img)
        if kind == "main" and os.environ.get('M6MODE'): u.mem_write(0x2001FC00, (int(os.environ['M6MODE'], 16)).to_bytes(4, 'little'))
        s.t = 0.0; s.log = []; s.sub = {}; s.rd = {}; s.wr = {}; s.en = s.load = s.cvr = s.last = 0; s.flag = False
        u.hook_add(UC_HOOK_CODE, s.code); u.hook_add(UC_HOOK_MEM_READ, s.read); u.hook_add(UC_HOOK_MEM_WRITE, s.write)
        u.hook_add(UC_HOOK_MEM_UNMAPPED, lambda uc, a, ad, sz, v, d: s.log.append((s.t, "UNMAPPED", hex(ad))) and False)
    def code(s, u, a, n, d):
        s.t += s.cpi / s.mhz
        if a == getattr(s, "brk", None): s.brk = None; s.hit = True; u.emu_stop(); return
        if a in s.sub: s.sub[a](s); u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR) | 1)
    def read(s, u, acc, a, n, v, d):
        if a in s.rd: u.mem_write(a, int(s.rd[a](s)).to_bytes(4, "little"))
        if 0xE000E010 <= a <= 0xE000E018: s.tick()
        if a == 0xE000E010: u.mem_write(a, (s.en | (0x10000 if s.flag else 0)).to_bytes(4, "little")); s.flag = False
        if a == 0xE000E018: u.mem_write(a, int(s.cvr).to_bytes(4, "little"))
    def tick(s):                                                    # SysTick counting down from its reload value
        if s.en & 1 and s.t > s.last:
            left = s.cvr - (s.t - s.last) * s.mhz
            if s.cvr == 0: left += s.load
            if left <= 0: s.flag = True; left = s.load + left if s.load else 0
            s.cvr = max(0, left)
        s.last = s.t
    def write(s, u, acc, a, n, v, d):
        if a in s.wr: s.log.append((s.t, s.wr[a], v & 0xFFFFFFFF))
        if 0xE000E010 <= a <= 0xE000E018: s.tick()
        if a == 0xE000E010: s.en = v & 7
        if a == 0xE000E014: s.load = v & 0xFFFFFF
        if a == 0xE000E018: s.cvr = 0; s.flag = False
    def b(s, a, v=None):
        if v is None: return s.u.mem_read(a, 1)[0]
        s.u.mem_write(a, bytes([v]))
    def run(s, fn, regs={}, n=4000000):
        u = s.u; u.reg_write(UC_ARM_REG_SP, 0x2001F000); u.reg_write(UC_ARM_REG_LR, 0x08001001); keep = [0x11111111 * i for i in range(4, 12)]
        for i, v in zip(range(4, 12), keep): u.reg_write([UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11][i - 4], v)
        for r, v in regs.items(): u.reg_write(r, v)
        try: u.emu_start(fn | 1, 0x08001000, count=n)
        except UcError as e: s.log.append((s.t, "ERROR", f"{e} pc={u.reg_read(UC_ARM_REG_PC):08x}"))
        got = [u.reg_read(r) for r in (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11)]
        s.clean = got == keep and u.reg_read(UC_ARM_REG_SP) == 0x2001F000 and u.reg_read(UC_ARM_REG_PC) & ~1 == 0x08001000
        return s

# ---------- hot-shoe chip
def delay(k): return lambda s: setattr(s, "t", s.t + s.u.reg_read(R) * k)
def reply(img, mode, cam, ready):
    c = Chip(img, "aux"); c.u.mem_write(0x2000026D, b"\xaa" * 8); c.b(0x20000106, mode); c.b(0x20000307, cam); c.b(0x20000113, ready); c.b(0x20000232, 1); c.run(0x08005F30)
    return bytes(c.u.mem_read(0x2000026D, 8)).hex(" "), c.clean, c.b(0x2000021C), [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
if part('chip'):
    print("Reply bytes (hot-shoe chip)")
    r = reply(NEW, 0, 0x24, 1); ok(r[0] == "30 60 00 14 00 00 00 00" and r[1] and not r[3], "M6 TTL, flash TTL, charged: " + r[0])
    r = reply(NEW, 0, 0x24, 0); ok(r[0] == "30 40 00 14 00 00 00 00" and r[1], "M6 TTL, flash TTL, charging: " + r[0])
    r = reply(NEW, 1, 0x24, 1); ok(r[0] == "1a e0 00 1e 40 81 00 20" and r[1], "M6 TTL, flash M, charged: " + r[0])
    same = all(reply(NEW, m, c, y)[:3] == reply(STOCK, m, c, y)[:3] for m in (0, 1, 2) for c in (0, 0x05, 0x2E, 0x14, 0x35, 0xFF) for y in (0, 1))
    ok(same, "any other camera, all modes: identical to stock (" + reply(STOCK, 0, 0x2E, 1)[0] + ")")

if part('chip'):
    def comp(v, cam=0x24):
        c = Chip(NEW, "aux"); c.b(0x20000307, cam); c.b(0x20000113, 1); c.b(0x2000010F, v & 255); c.run(0x08005F30); return c.b(0x2000026F) if c.clean else None
    want = {v: (0x20 | v if v > 0 else -v) for v in range(-18, 19, 2)}; got = {v: comp(v) for v in want}
    ok(got == want and comp(40) == 0 and comp(6, cam=0x2E) == 0, "compensation -3..+3 in thirds -> byte 3: " + " ".join(f"{v}:{x:02X}" for v, x in got.items()))

def shot(img, mode, cam, green_at, r115=0, blip=None):
    c = Chip(img, "aux"); c.b(0x20000106, mode); c.b(0x20000307, cam); c.b(0x20000115, r115); c.b(0x20000114, 0x18)
    clr = lambda s, m: any(l[1] == "PR" and l[2] & m for l in s.log)
    c.rd = {0x40010414: lambda s: (0 if clr(s, 0x800) else 0x800) | (2 if green_at is not None and s.t >= green_at and not clr(s, 2) else 0),
            0x48000010: lambda s: 2 if (green_at is not None and s.t >= green_at) or (blip and blip <= s.t < blip + 2.0) else 0}
    c.wr = {0x48000418: "PB7 high", 0x48000428: "PB7 low", 0x40010414: "PR"}
    for a, k in ((0x08005F10, 1.0), (0x08005EB0, 1.0), (0x08005ED0, 0.94), (0x08005EF0, 1.0)): c.sub[a] = delay(k)
    c.t0 = c.t; c.run(0x080029C0); lo = next((t for t, n, v in c.log if n == "PB7 low" and v == 0x80), None); hi = next((t for t, n, v in c.log if n == "PB7 high" and v == 0x80), None)
    return lo, hi, c
if part('chip'):
    print("Shot (hot-shoe chip): when it lets go of the line to the main chip, us after X")
    for g in (45, 130, 245, 1215, 2700):
        lo, hi, c = shot(NEW, 0, 0x24, g); ok(lo is not None and hi is not None and 0 <= hi - g < 5 and c.clean and 5000 < c.t < 7000 and any(n == "PR" and v == 2 for _, n, v in c.log), f"green at {g}: line low at {lo:.1f}, released {hi - g:+.2f} us after green, deaf to X bounce until {c.t:.0f} us, green's interrupt cleared")
    lo, hi, c = shot(NEW, 0, 0x24, None); ok(3150 < hi - lo < 4900 and c.clean and 5000 < c.t < 7000, f"no stop: released after {hi - lo:.0f} us (safety limit), deaf to X bounce until {c.t:.0f} us")
    lo, hi, c = shot(NEW, 0, 0x24, 200, r115=1); ok(hi is not None and 0 <= hi - 200 < 5, "same with the 'message complete' flag set")
    lo, hi, c = shot(NEW, 0, 0x24, 900, blip=300); ok(0 <= hi - 900 < 5, f"a 2 us spike at 300 us does not stop it (released at {hi:.1f})")
    lo, hi, c = shot(NEW, 0, 0x24, 0); ok(hi - lo < 8 and c.clean, f"green already high: released after {hi - lo:.1f} us")
    for m, cam in ((1, 0x24), (0, 0x2E), (1, 0x2E)):
        A, B = shot(STOCK, m, cam, 300), shot(NEW, m, cam, 300); ok(A[0] and abs(A[1] - B[1]) < 3 and B[2].clean, f"flash mode {m}, camera {cam:02X}: line held {B[1]-B[0]:.0f} us, stock {A[1]-A[0]:.0f}")

    print("Camera bytes: where the SPI interrupt puts them")
    c = Chip(NEW, "aux"); c.b(0x20000279, 0x80); W = bytes.fromhex("00200024000000D80011"); q = {"i": 0}
    c.sub[0x080039F0] = lambda s: None
    for w in W:
        c.u.mem_write(0x40013008, (3).to_bytes(4, "little")); c.rd = {0x4001300C: lambda s, w=w: w}; c.u.mem_write(0x20000348, (0x40013000).to_bytes(4, "little")); c.run(0x08004558)
    got = bytes(c.u.mem_read(0x20000304, 10)); ok(got == W and got[3] == 0x24, f"buffer at 0x20000304: {got.hex(' ')} -> camera type at 0x20000307, film speed at 0x20000305")

# ---------- main chip
def fire(img, stop_at, heat_real=False, master=0, film=0xA5, slow=0, on_at=0, fn=0x0800F7D4, c=None, t0=0.0, shoe=1, wide=0, note=None, again=False):
    c = c or Chip(img, "main"); c.log.clear(); c.t = c.last = t0; c.mhz = 56 if slow else 168; c.b(0x20000089, slow if note is None else note); c.b(0x20000E8B, film); c.b(0x20000584, 0); c.b(0x20000603, wide); c.b(0x2000060D, shoe if fn == 0x0800F7D4 else 0)
    c.u.mem_write(0x40023804, (((56 if slow else 168) << 6) | 4).to_bytes(4, "little"))
    if not again: c.b(0x200005CC, 1)
    c.b(0x2000060C, 77); c.b(0x200005CF, 1); c.b(0x2000055C, master)
    c.rd = {0x40020010: lambda s: 0 if stop_at is not None and on_at <= s.t < stop_at else 0x400}
    c.wr = {0x40020018: "PA1", 0x40013C14: "PR", 0x20000608: "R608"}
    c.sub[0x080279FC] = lambda s: (s.log.append((s.t, "pause", s.u.reg_read(R))), delay(1)(s))
    if not heat_real: c.sub[0x08013E10] = lambda s: s.log.append((s.t, "heat", s.b(0x2000060C)))
    c.run(fn); on = next((t for t, n, v in c.log if n == "PA1" and v == 2), None); off = next((t for t, n, v in c.log if n == "PA1" and v == 0x20000), None)
    return on, off, c
if part('burst'):
    print("Burst (main chip): PA10 released at a given time")
    for s, h in ((20, 50), (45, 50), (60, 60), (98, 70), (100, 80), (110, 80), (165, 90), (400, 100), (1500, 100), (2900, 100)):
        on, off, c = fire(NEW, s); H = [v for _, n, v in c.log if n == "heat"]; ok(on and 0 <= off - s < 1 and H == [h] and c.b(0x2000060C) == 77 and c.b(0x200005CF) == 0 and c.b(0x20000509) == (h < 90) and c.clean, f"stop at {s}: tube on {on:.1f}, off {off - s:+.2f} us after the stop, burnt {off - on:.0f} us, heat step {H}, setting restored")
if part('limit'):
    on, off, c = fire(NEW, 1e9); ok(2950 < off - on < 3050 and c.clean and [v for _, n, v in c.log if n == "heat"] == [100], f"never stopped: tube off after {off - on:.0f} us")
    A, B = fire(STOCK, None, shoe=0), fire(NEW, None, shoe=0); ok(abs((A[1] - A[0]) - (B[1] - B[0])) < 1 and not [1 for l in B[2].log if l[1] == "heat"] and [v for _, n, v in A[2].log if n == "pause"] == [v for _, n, v in B[2].log if n == "pause"] and B[2].clean, f"line not low (test button, radio, slave): burst {B[1]-B[0]:.1f} us, stock {A[1]-A[0]:.1f}, same pauses, no heat count")
    A, B = fire(STOCK, 1e9, master=1), fire(NEW, 1e9, master=1); ok(A[0] is None and B[0] is None and B[2].clean and [(n, v) for _, n, v in A[2].log] == [(n, v) for _, n, v in B[2].log], "radio master on: no local burst, pauses and everything else as stock, no heat count")
    for name, film in (("other camera or bare contact", 0), ("stock group value in the flag byte", 100)):
        A, B = fire(STOCK, 1e9, film=film), fire(NEW, 1e9, film=film); ok(abs((A[1] - A[0]) - (B[1] - B[0])) < 1 and [n for _, n, v in A[2].log] == [n for _, n, v in B[2].log] and B[2].clean, f"line low but no film flag ({name}): burst {B[1]-B[0]:.1f} us, stock {A[1]-A[0]:.1f}")
    on, off, c = fire(NEW, 400, slow=1); ok(0 <= off - 400 < 1.5 and c.clean, f"slow clock (56 MHz): off {off - 400:+.2f} us after the stop"); on, off, c = fire(NEW, 1e9, slow=1); ok(2950 < off - on < 3050, f"slow clock, no stop: {off - on:.0f} us")
if part('edge'):
    w = [fire(NEW, 2998.0 + k / 20) for k in range(0, 12)]; H = [[v for _, n, v in c.log if n == "heat"] for _, _, c in w]; ok(all(h == [100] for h in H) and all(b - a < 3002 for a, b, _ in w), "stop at the very moment the time runs out: always counted as a full burst")
if part('heat'):
    c = Chip(NEW, "main"); shots = 0; err = []
    while shots < 80 and c.b(0x200005CE) == 0: c.u.mem_write(0x2001FA00, bytes(4)); fire(NEW, 1e9, heat_real=True, c=c); shots += 1; err += [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
    print(f"      heat counter after {shots} full bursts without a pause: {int.from_bytes(c.u.mem_read(0x20000640, 2), 'little')}, overheat lock {c.b(0x200005CE)}"); ok(c.b(0x200005CE) == 1 and not err, "the stock overheat lock closes on repeated full TTL bursts")

if part('status'):
    print("Status byte for the main chip, first reply byte, pulse decoder (hot-shoe chip)")
PK, LAST = 0x200002D4, 0x200002EC
def status(c, mode, cam, settings_changed=0, r115=0, group=2):      # one 40-tick turn of the chip's main loop: 0x0800515C with the wire to the main chip faked
    c.b(0x20000106, mode); c.b(0x20000307, cam); c.b(0x20000115, r115); c.b(0x20000104, 1); c.b(0x2000011A, 1); c.b(0x20000236, group); c.log.clear()
    c.sub[0x08005040] = lambda s: s.b(0x20000268, settings_changed)
    def send(s): s.log.append((s.t, "SENT", bytes(s.u.mem_read(PK, 24)))); s.u.mem_write(LAST, bytes(s.u.mem_read(PK, 24)))
    c.sub[0x08004FDC] = send; c.sub[0x08004390] = lambda s: None; c.run(0x0800515C)
    sent = [v for _, n, v in c.log if n == "SENT"]; bad_ = [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
    return (sent[-1] if sent else None), c.clean and not bad_
if part('status'):
    c = Chip(NEW, "aux"); steps = []; main_flag = 0
    for what, mode, cam, chg in (("camera still unknown", 0, 0, 0), ("M6 TTL seen, flash in TTL", 0, 0x24, 0), ("nothing new", 0, 0x24, 0), ("switched to M", 1, 0x24, 1), ("next turn", 1, 0x24, 0), ("switched back to TTL", 0, 0x24, 1), ("next turn", 0, 0x24, 0), ("other camera", 0, 0x2E, 0)):
        sent, good = status(c, mode, cam, chg); main_flag = sent[0x17] if sent else main_flag; steps.append((what, main_flag == 0xA5, good))
    ok([x[1] for x in steps] == [False, True, True, True, False, False, True, False] and all(x[2] for x in steps), "main chip's film flag over time: " + ", ".join(f"{a} {'ON' if b else 'off'}" for a, b, _ in steps))
def restart(img, was):                                              # only the hot-shoe chip restarts; the main chip still holds "was"
    c = Chip(img, "aux"); c.sub[0x080050D0] = c.sub[0x08005EB0] = lambda s: None; c.sub[0x08005040] = lambda s: s.b(0x20000268, 1); c.run(0x08004F38); good = c.clean and not [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
    n, g0 = status(c, 0, 0, 1); good = good and g0 and n is None      # the main chip changes a setting first: must not swallow it
    a, g1 = status(c, 0, 0); b, g2 = status(c, 0, 0); return (a[0x17] if a else was), b is None, good and g1 and g2
if part('status'):
    r = restart(NEW, 0xA5); ok(r[0] != 0xA5 and r[1] and r[2], f"hot-shoe chip restarted without a camera: the main chip's old film flag is overwritten within 40 ticks (now {r[0]:02X}), then quiet")
def talk(img, mode, cam):
    c = Chip(img, "aux"); s1, g = status(c, mode, cam, r115=1); return s1[8] & 0x40, g
if part('status'):
    ok(talk(NEW, 0, 0x24) == (0, True) and talk(NEW, 0, 0x2E) == (0x40, True) == talk(STOCK, 0, 0x24), "'digital camera talking' bit: off for the M6 TTL, on for others as stock")
def seq(img):
    c = Chip(img, "aux"); return [status(c, m, cam, ch, r115=y, group=g)[0] for m, cam, ch, y, g in ((0, 0x2E, 0, 0, 0), (1, 0x2E, 1, 0, 1), (2, 0x2E, 0, 1, 2), (0, 0, 1, 1, 0), (1, 0x14, 0, 0, 2))]
if part('status'):
    ok(seq(NEW) == seq(STOCK), "status packets for other cameras: byte for byte as stock, sent at the same moments")
def ready(low):
    c = Chip(NEW, "aux"); c.rd = {0x48000410: lambda s: 0 if low else 0x40}; c.sub[0x08005EB0] = lambda s: None
    for _ in range(6): c.run(0x080024CC)
    return c.b(0x20000113), c.clean
if part('status'):
    print(f"      ready line PB6 low -> ready flag {ready(1)}, high -> {ready(0)}")
def firstbyte(v):
    c = Chip(NEW, "aux"); c.b(0x2000026D, v); c.sub[0x08003CC0] = lambda s: s.log.append((s.t, "SPI", s.b(s.u.reg_read(UC_ARM_REG_R1)))); c.run(0x080027A2, {UC_ARM_REG_R0: 0x20000276, UC_ARM_REG_R4: 0}, n=40); return next((v for _, n, v in c.log if n == "SPI"), None)
if part('status'):
    ok((firstbyte(0x30), firstbyte(0x1A), firstbyte(0x5A), firstbyte(0)) == (0x30, 0x1A, 0x5A, 0x5A), "first byte sent = reply buffer; 5A if the buffer is still empty")
def pulse(img, us):
    c = Chip(img, "aux"); c.u.mem_write(0x20000348, (0x40013000).to_bytes(4, "little")); c.sub[0x08003CC0] = lambda s: None; c.sub[0x08005ED0] = lambda s: setattr(s, "t", s.t + s.u.reg_read(R) * 0.94)
    c.rd = {0x48000010: lambda s: 2 if s.t < us else 0}; c.run(0x08002718); return {0xC0: "answer", 0x80: "listen"}.get(c.b(0x20000279), "ignored"), c.t
if part('status'):
    P = {us: pulse(NEW, us)[0] for us in (30, 85, 100, 158, 160, 300, 7000)}; ok(P == {30: "ignored", 85: "answer", 100: "answer", 158: "listen", 160: "listen", 300: "ignored", 7000: "ignored"}, f"pulse lengths in us: {P}"); ok(pulse(NEW, 7000)[1] < 260, f"a long green pulse blocks the chip for {pulse(NEW, 7000)[1]:.0f} us (stock {pulse(STOCK, 7000)[1]:.0f})")

if part('both'):
    print("Both chips together: X falls at 0, green rises at the given time")
def both(img, green, mode=0, cam=0x24):
    lo, hi, a = shot(img, mode, cam, green); sent, _ = status(Chip(img, "aux"), mode, cam); film = sent[0x17]
    on, off, m = fire(img, hi, on_at=lo, film=film, fn=0x08010448, t0=lo + 0.3); return on, off, m, [v for _, n, v in m.log if n == "heat"]
if part('both'):
    for g in (129, 155, 245, 1215, None):
        on, off, m, h = both(NEW, g); ok(on and m.clean and (0 <= off - g < 5 if g else 2950 < off - on < 3050), f"green {g}: tube on {on:.1f}, off {off:.1f} us" + (f" = {off - g:+.1f} us after green" if g else " (no stop: full burst)") + f", heat step {h}")
    for g in (0, 40): on, off, m, h = both(NEW, g); ok(on is None and m.clean, f"green {g}: enough light before the flash starts, tube stays dark")
    for g in (75, 88, 95): on, off, m, h = both(NEW, g); ok(on is None or (m.clean and 0 <= off - g < 5), f"green {g} (just as the tube starts): " + ("tube stays dark" if on is None else f"{off - on:.1f} us"))
    on, off, m, h = both(NEW, None, cam=0x2E); so = both(STOCK, None, cam=0x2E); ok(abs((off - on) - (so[1] - so[0])) < 1 and not h, f"TTL mode on a camera that is no M6 TTL: {off - on:.1f} us, stock {so[1] - so[0]:.1f}")
if part('m7'):
    print("Leica M7 (0x25 Manual, 0x15 AUTO, 12-byte messages, M7FLAG 0xA7)")
    for cam, label in ((0x25, "M7 Manual"), (0x15, "M7 AUTO")):
        r = reply(NEW, 0, cam, 1); ok(r[0] == "30 60 00 14 00 00 00 00" and r[1] and not r[3], f"{label}, flash TTL, charged: {r[0]}")
        r = reply(NEW, 0, cam, 0); ok(r[0] == "30 40 00 14 00 00 00 00" and r[1], f"{label}, flash TTL, charging: {r[0]}")
        r = reply(NEW, 1, cam, 1); ok(r[0] == "1a e0 00 1e 40 81 00 20" and r[1], f"{label}, flash M, charged: {r[0]}")
        r = reply(NEW, 1, cam, 0); ok(r[0] == "1a c0 00 1e 40 81 00 20" and r[1], f"{label}, flash M, charging: {r[0]}")
        r = reply(NEW, 2, cam, 1); ok(r[0] == "1a e0 00 1e 40 81 00 20" and r[1], f"{label}, flash Multi, charged: {r[0]}")
        def comp_m7(v, cam=cam):
            c = Chip(NEW, "aux"); c.b(0x20000307, cam); c.b(0x20000113, 1); c.b(0x2000010F, v & 255); c.run(0x08005F30); return c.b(0x2000026F) if c.clean else None
        want = {v: (0x20 | v if v > 0 else -v) for v in range(-18, 19, 2)}; got = {v: comp_m7(v) for v in want}
        ok(got == want and comp_m7(40) == 0, f"{label}: compensation -3..+3 in thirds -> byte 3")
    # Back-to-back 12-byte M7 packets separated by stock SPI byte-gap timeout (0x0800497A)
    c = Chip(NEW, "aux"); c.b(0x20000318, 0xEE); c.sub[0x080039F0] = lambda s: None
    for a in (0x08002E9A, 0x0800431C, 0x08003C08, 0x08004C58): c.sub[a] = lambda s: None
    for label, hx, want_b4, want_iso in (
        ("Manual 1/50 ISO 400", "00200025008000DAAF110000", 0x25, 0x20),
        ("Manual 1/125 ISO 400", "0020002502800060B8110000", 0x25, 0x20),
        ("AUTO ISO 400", "00200015028000DA80130000", 0x15, 0x20),
        ("Manual 1/50 ISO 100", "00180025028000DABE110000", 0x25, 0x18),
    ):
        c.b(0x20000279, 0x80); W = bytes.fromhex(hx)
        for w in W:
            c.u.mem_write(0x40013008, (3).to_bytes(4, "little")); c.rd = {0x4001300C: lambda s, w=w: w}; c.u.mem_write(0x20000348, (0x40013000).to_bytes(4, "little")); c.run(0x08004558)
        rxcnt = c.b(0x20000277); got = bytes(c.u.mem_read(0x20000304, 12))
        # Run 10 ticks of stock's SPI gap timeout path (0x0800497A with r4=RCC, r6=0x1000, r7=0x20000276)
        for _ in range(10):
            sp = 0x2001EFE8; c.u.mem_write(sp, b"".join(x.to_bytes(4, "little") for x in (0, 0x40021000, 0, 0x1000, 0x20000276, 0x08001001)))
            c.u.reg_write(UC_ARM_REG_SP, sp); c.u.reg_write(UC_ARM_REG_LR, 0x08001001)
            c.u.reg_write(UC_ARM_REG_R4, 0x40021000); c.u.reg_write(UC_ARM_REG_R6, 0x1000); c.u.reg_write(UC_ARM_REG_R7, 0x20000276)
            c.u.emu_start(0x0800497A | 1, 0x08001000, count=20000)
        ok(rxcnt == 12 and c.b(0x20000277) == 0 and c.b(0x20000279) == 0 and got == W and got[3] == want_b4 and got[1] == want_iso and c.b(0x20000115) == 0 and c.b(0x20000318) == 0xEE,
           f"12-byte M7 RX + timeout reset ({label}): {got.hex(' ')}")
    for cam, label in ((0x25, "M7 Manual"), (0x15, "M7 AUTO")):
        for g in (45, 130, 245, 1215, 2700):
            lo, hi, c = shot(NEW, 0, cam, g); ok(lo is not None and hi is not None and 0 <= hi - g < 5 and c.clean and 5000 < c.t < 7000 and any(n == "PR" and v == 2 for _, n, v in c.log), f"{label} shot green {g}: released {hi - g:+.2f} us")
        lo, hi, c = shot(NEW, 0, cam, None); ok(3150 < hi - lo < 4900 and c.clean, f"{label} shot no stop: {hi - lo:.0f} us")
        lo, hi, c = shot(NEW, 0, cam, 200, r115=1); ok(hi is not None and 0 <= hi - 200 < 5, f"{label} shot with r115=1")
        lo, hi, c = shot(NEW, 0, cam, 900, blip=300); ok(0 <= hi - 900 < 5, f"{label} 2 us spike ignored")
        lo, hi, c = shot(NEW, 0, cam, 0); ok(hi - lo < 8 and c.clean, f"{label} green already high")
        for m in (1, 2):
            A, B = shot(STOCK, m, cam, 300), shot(NEW, m, cam, 300); ok(A[0] and abs(A[1] - B[1]) < 3 and B[2].clean, f"{label} mode {m}: stock timing")
    c = Chip(NEW, "aux"); fl = 0; iso_s = 0; trace = []
    for what, mode, cam, iso, chg in (
        ("unknown", 0, 0, 0, 0),
        ("M7 M ISO400", 0, 0x25, 0x20, 0),
        ("M7 AUTO ISO400", 0, 0x15, 0x20, 0),
        ("M7 ISO100+chg", 0, 0x15, 0x18, 1),
        ("next", 0, 0x15, 0x18, 0),
        ("to M", 1, 0x15, 0x18, 1),
        ("next", 1, 0x15, 0x18, 0),
        ("to TTL", 0, 0x25, 0x18, 1),
        ("next", 0, 0x25, 0x18, 0),
        ("M6+chg", 0, 0x24, 0x20, 1),
        ("next", 0, 0x24, 0x20, 0),
        ("other", 0, 0x2E, 0x20, 0),
    ):
        c.b(0x20000305, iso); sent, good = status(c, mode, cam, chg)
        if sent: fl, iso_s = sent[0x17], sent[0x16]
        trace.append((what, fl, iso_s, good))
    ok([x[1] for x in trace] == [0xC1, 0xA7, 0xA7, 0xA7, 0xA7, 0xA7, 0, 0, 0xA7, 0xA7, 0xA5, 0] and trace[4][2] == 0x18 and trace[6][2] == 0x18 and all(x[3] for x in trace),
       "M7 status & ISO timeline: " + ", ".join(f"{w}:{f:02X}/{i:02X}" for w, f, i, _ in trace))
    ok(talk(NEW, 0, 0x25) == (0, True) and talk(NEW, 0, 0x15) == (0, True), "'digital camera talking' bit off for M7 Manual and AUTO")
    r = restart(NEW, 0xA7); ok(r[0] != 0xA7 and r[1] and r[2], f"hot-shoe restart clears old M7 flag ({r[0]:02X})")
    # Full two-chip firing with M7WORD picked
    os.environ['M6MODE'] = '0x374D5F4E'
    for cam, label in ((0x25, "M7 Manual"), (0x15, "M7 AUTO")):
        for g in (129, 155, 245, 1215, None):
            on, off, m, h = both(NEW, g, cam=cam)
            ok(on and m.clean and (0 <= off - g < 5 if g else 2950 < off - on < 3050), f"both chips {label} green {g}: on {on:.1f}, off {off:.1f}, heat {h}")
        for g in (0, 40):
            on, off, m, h = both(NEW, g, cam=cam); ok(on is None and m.clean, f"both chips {label} early stop {g}: tube stays dark")
    on, off, c = fire(NEW, 1e9, film=0xA7, wide=1); ok(480 < off - on < 500 and c.clean, f"M7 wide panel full burst: {off - on:.1f} us")
    on, off, c = fire(NEW, 1e9, film=0xA7, fn=0x08010448, heat_real=True); on2, _, c = fire(NEW, 1e9, film=0xA7, fn=0x08010448, heat_real=True, c=c, again=True)
    ok(on is not None and on2 is None and c.b(0x200005CC) == 0, "M7 60 ms capacitor lock blocks immediate second trigger")
    c = Chip(NEW, "main"); shots = 0; err = []
    while shots < 80 and c.b(0x200005CE) == 0: c.u.mem_write(0x2001FA00, bytes(4)); fire(NEW, 1e9, film=0xA7, heat_real=True, c=c); shots += 1; err += [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
    ok(c.b(0x200005CE) == 1 and not err, f"M7 overheat lock closes after {shots} full bursts")
    # Strict cross-camera & safety isolation
    so = both(STOCK, None, cam=0x2E); base = so[1] - so[0]
    for cam, label in ((0x24, "M6 TTL"), (0x00, "silent/CLE"), (0x2E, "digital")):
        on, off, m, h = both(NEW, None, cam=cam); ok(on and abs((off - on) - base) < 1 and not h and m.clean, f"M7 picked on {label}: safe stock pop {off - on:.1f} us")
    for wl in (1, 2, 3, 4):
        c = Chip(NEW, "main"); c.b(0x200003D8, wl); on, off, c = fire(NEW, 1e9, film=0xA7, c=c); ok(on is None or off - on < 28, f"M7 picked, wireless {wl}: no film burst")
    for t, fn, kw in (("TEST button", 0x0800F7D4, dict(shoe=0)), ("radio/sync", 0x080105F4, {})):
        A, B = fire(STOCK, 1200, film=0xA7, fn=fn, **kw), fire(NEW, 1200, film=0xA7, fn=fn, **kw)
        ok(A[0] and B[0] and abs((B[1] - B[0]) - (A[1] - A[0])) < 1.5 and B[2].clean, f"M7 picked, {t}: stock pop {B[1] - B[0]:.1f} us")
    for word, wname in (("0x364D5F4E", "M6 picked"), ("0x0", "plain TTL")):
        os.environ['M6MODE'] = word
        for cam in (0x25, 0x15):
            on, off, m, h = both(NEW, None, cam=cam); ok(on and abs((off - on) - base) < 1 and not h and m.clean, f"{wname} on M7 ({cam:02X}): safe stock pop {off - on:.1f} us")
    os.environ['M6MODE'] = '0x364D5F4E'
if part('gpt'):
    print("GPT's findings (gpt-4-patchreview.md)")
    on, off, c = fire(NEW, 1e9, slow=1, note=0); ok(2950 < off - on < 3000 and c.clean, f"1 clock still 56 MHz but stock's note already says 168: {off - on:.0f} us")
    on, off, c = fire(NEW, 1e9, slow=0, note=1); ok(2950 < off - on < 3000 and c.clean, f"1 the other way round: {off - on:.0f} us")
    on, off, c = fire(NEW, 1e9); ok(off - on < 3000, f"4 tube on to tube off, never stopped: {off - on:.1f} us, under 3000")
    on, off, c = fire(NEW, 1e9, wide=1); ok(480 < off - on < 500 and c.clean and [v for _, n, v in c.log if n == "heat"] == [100], f"2 wide panel, never stopped: {off - on:.1f} us (stock full power 500)")
    for s, h in ((45, 50), (60, 70), (80, 80), (110, 80), (165, 90), (250, 100)):
        on, off, c = fire(NEW, s, wide=1); H = [v for _, n, v in c.log if n == "heat"]; d = off - on; T = (39, 54, 76, 113, 201); want = 50 + 10 * sum(d > x for x in T); ok(H == [want] and c.clean, f"2 wide panel, {d:.0f} us: heat step {H}")
    on, off, c = fire(NEW, 1e9, fn=0x08010448, heat_real=True); first = (on, off, c.b(0x200005CC)); on2, off2, c = fire(NEW, 1e9, fn=0x08010448, heat_real=True, c=c, again=True)
    ok(first[0] and first[2] == 0 and on2 is None and c.clean, f"3 full burst, ready afterwards {first[2]}; a second trigger right behind it: {'stays dark' if on2 is None else 'FIRES'}")
    def raw(c, volts):
        for o in (8, 0x18, 0x28, 0x38): c.u.mem_write(0x20000ED8 + o, (volts * 4).to_bytes(4, "little"))
    def service(c):                                                # stock's own 5 ms service 0x0802D6B0 with the ADC driver and the unrelated parts faked
        for a in (0x08011434, 0x080115B0, 0x0800CF90, 0x0800DC5C, 0x0804EE60, 0x0801618C, 0x08010B1C, 0x080143C0, 0x0800E044, 0x08015FFC, 0x08014498, 0x080158F4): c.sub[a] = lambda s: None
        c.b(0x20000078, 0x0C); c.b(0x200005F0, 0x7B); c.b(0x20000577, 0)
    def charger(c): return c.u.mem_read(0x40020814, 1)[0] >> 3 & 1
    LK = 0x2001FA00
    def shot3(img, stop, before, real_heat=True):
        c = Chip(img, "main"); c.u.mem_write(LK, bytes.fromhex("c3a55a17")); service(c); raw(c, before)
        for k in range(8): c.run(0x0802D6B0)
        fire(img, stop, fn=0x08010448, heat_real=real_heat, c=c, again=True); service(c); return c
    for v, lo, hi in ((390, 99, 99), (470, 11, 12), (495, 11, 12), (507, 11, 12)):
        c = shot3(NEW, 200, 495); o = []
        for k in range(40): raw(c, 495 if k == 0 else v); c.run(0x0802D6B0); o.append(c.b(0x200005CC))
        k = o.index(1) if 1 in o else 99; bad_ = [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
        ok(lo <= k <= hi and not bad_, f"3 capacitor really at {v} after the shot, first an old sample: " + ("not ready while low" if k == 99 else f"ready again after {k} rounds of 5 ms") + f" {bad_[:1] or ''}")
    def history(img):                                              # charger pin round by round, capacitor full before and after a very short flash
        c = shot3(img, 62, 511); o = []
        for k in range(30): raw(c, 511); c.run(0x0802D6B0); o.append(charger(c))
        return o, bytes(c.u.mem_read(0x2000050E, 7)).hex()
    A, B = history(STOCK), history(NEW); ok(A == B and not any(B[0]), f"3 capacitor full (511): charger stays off, round by round as stock")
    def between(at):                                               # the shoe interrupt lands inside the 5 ms service, at one instruction
        c = Chip(NEW, "main"); service(c); raw(c, 495)
        for k in range(8): c.run(0x0802D6B0)
        c.b(0x200005CC, 1); u = c.u; u.reg_write(UC_ARM_REG_SP, 0x2001E000); u.reg_write(UC_ARM_REG_LR, 0x08001001); c.log.clear()
        c.brk = at; c.hit = False; u.emu_start(0x0802D6B1, 0x08001000, count=200000); assert c.hit
        assert u.reg_read(UC_ARM_REG_PC) & ~1 == at, hex(u.reg_read(UC_ARM_REG_PC)); ctx = u.context_save(); hold = dict(c.sub)
        on, _, _ = fire(NEW, 1e9, fn=0x08010448, heat_real=True, c=c, again=True); u.context_restore(ctx); c.sub = hold; u.emu_start(at | 1, 0x08001000, count=200000); r = c.b(0x200005CC)
        on2, _, _ = fire(NEW, 1e9, fn=0x08010448, heat_real=True, c=c, again=True); return on is not None, r, on2 is not None
    spots = (0x0802D6BC, 0x08010B4C, 0x08010B5C, 0x08010B90, 0x08010C60, 0x0802D6DC, SM["tick"], 0x0801093C, 0x080106F8, 0x080107E6, 0x0800DAD8)
    r = {hex(a): between(a) for a in spots}; ok(all(x == (True, 0, False) for x in r.values()), f"3 shoe trigger in the middle of the 5 ms service, {len(spots)} places: never ready on the old measurement, second trigger stays dark {[k for k, x in r.items() if x != (True, 0, False)]}")
    late = [between(x) for x in (0x0800DADC, 0x0800DB08)]; ok(all(x[0] and not x[2] for x in late), f"3 the same in the few instructions where stock is just about to write 'ready' (it then says {[x[1] for x in late]}): the second trigger still stays dark")
    c = Chip(NEW, "main"); c.u.mem_write(0x2001FFF0, bytes.fromhex("5f5a5afa")); service(c); raw(c, 495); W = []
    c.u.hook_add(UC_HOOK_MEM_WRITE, lambda u, acc, ad, n, v, d: W.append(ad), begin=0x2001F438, end=0x2001FFFF); fire(NEW, 1e9, fn=0x08010448, heat_real=True, c=c); service(c); lk = c.u.mem_read(LK, 4).hex()
    for k in range(14): c.run(0x0802D6B0)
    ok(c.u.mem_read(0x2001FFF0, 4).hex() == "5f5a5afa" and set(W) == {LK} and lk == "0c5c7af1" and c.b(0x200005CC) == 1, "8 stock's restart marker 0x2001FFF0 survives a film burst and the whole countdown; only the lock word itself is written up there")
    def boots(garbage):
        c = Chip(NEW, "main"); c.u.mem_write(LK, garbage.to_bytes(4, "little")); service(c); raw(c, 495); n = 0
        while c.b(0x200005CC) == 0 and n < 60: c.run(0x0802D6B0); n += 1
        return n
    n = [boots(g) for g in (0, 0xFFFFFFFF, 0x175AA5C3, 0xF17A5C00, 0xF17A5C0D, 0xF17A5C0C)]; ok(max(n[:5]) == n[0] and n[5] <= 14, f"3 whatever that memory holds at power-on: ready after {n} rounds")
    for t, fn, kw in (("TEST button", 0x0800F7D4, dict(shoe=0)), ("radio receiver or sync socket", 0x080105F4, {})):
        A, B = fire(STOCK, 1200, fn=fn, **kw), fire(NEW, 1200, fn=fn, **kw); ok(A[0] and B[0] and abs((B[1] - B[0]) - (A[1] - A[0])) < 1.5 and B[2].clean, f"6 {t} while the line is low and the film flag is on: {B[1] - B[0]:.1f} us, stock {A[1] - A[0]:.1f}")
    on, off, m, h = both(NEW, 75); ok(on is None and m.clean and not h, "7 stop at 75 us, between the trigger check and the tube: stays dark")
if __name__ == "__main__": sys.exit(bad > 0)
