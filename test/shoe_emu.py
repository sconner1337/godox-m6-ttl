"""The whole hot-shoe chip of the iT30Pro N in the emulator, from reset: its own main loop, interrupts, sleep, and the wires on its foot. No hardware.
Time is counted in Cortex-M0 cycles at 16 MHz (loads and stores 2, taken branches 3, calls 4, push/pop 1 + registers). While the main loop only waits, time jumps to the next event.
The main chip is faked byte by byte (settings D0, status B0). The foot: green = PA6 (reads) and PA7 (pulls low when 0 ... or is wired straight, see `wiring`), blue = PA5, X = PA11, PB0 = Nikon's 4th pin."""
import os, sys, io, contextlib, struct, copy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE]
from patched import N as bn
from unicorn import *
from unicorn.arm_const import *
with contextlib.redirect_stdout(io.StringIO()): STOCK, NEW, _, SA, SM = bn.build()
G = [getattr(sys.modules["unicorn.arm_const"], f"UC_ARM_REG_R{i}") for i in range(13)] + [UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_XPSR]
STOP = 0x08001000; MHZ = 16
IRQ = {5: 21, 7: 23, 19: 35, 2: 18}                                     # interrupt number: vector
GPIOA, GPIOB, EXTI = 0x48000000, 0x48000400, 0x40010400
def cost(op, op2):                                                      # cycles of a 16-bit Thumb instruction on the M0, not taken
    if op >> 12 in (5, 6, 7, 8, 9) or op >> 11 == 9: return 2           # loads and stores, also from the literal pool
    if op & 0xF600 == 0xB400: return 1 + bin(op & 0x1FF).count("1") + (3 if op & 0x0900 == 0x0900 else 0)
    if op >> 12 == 12: return 1 + bin(op & 0xFF).count("1")
    if op >> 11 == 30: return 4 if op2 & 0x5000 == 0x5000 else 3        # bl; msr, mrs, dsb
    if op >> 11 == 28 or op & 0xFF00 == 0x4700: return 3
    return 1

class Shoe:
    def __init__(s, img=None, picked=0, comp=0, mode=0, ready=1, wiring="diode", blue_reads=True, main=None, power=30):
        img = NEW if img is None else img; s.img = img; s.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for a, n in ((0x08000000, 0x20000), (0x20000000, 0x2000), (0x40000000, 0x30000), (0x48000000, 0x2000), (0xE000E000, 0x1000), (0x1FFFF000, 0x1000)): u.mem_map(a, n)
        u.mem_write(bn.AUX_RUN, img[bn.AUX_FILE:bn.AUX_FILE + 0x8000]); u.mem_write(0x20000000, b"\xa5" * 0x2000)
        s.code = bytes(img[bn.AUX_FILE:bn.AUX_FILE + 0x8000]); s.C = {}
        s.cy = 0; s.prev = None; s.isr = 0; s.stack = []; s.pr = 0; s.log = []; s.events = []; s.next_tick = None; s.dead = None; s.asleep = False; s.stop_ok = False
        s.picked, s.comp, s.mode, s.ready, s.power, s.wiring, s.blue_reads = picked, comp, mode, ready, power, wiring, blue_reads; s.rest = 0
        s.cam_green = s.cam_blue = None; s.x = 1; s.nikon = 0; s.sent = []; s.settings = 0; s.wire = []; s.clash = 0; s.clash_at = None; s.lines = None; s.burn = []; s.link = None; s.links = []
        s.last_lv = (0, 1, 1, 0); s.odr = {GPIOA: 0, GPIOB: 0}; s.reg = {GPIOA: [0x28000000, 0x24000000], GPIOB: [0, 0]}; s.nvic = 0; s.seen = 0
        s.hooks(); sp, pc = struct.unpack_from("<II", s.code, 0); u.reg_write(UC_ARM_REG_SP, sp); u.reg_write(UC_ARM_REG_PC, pc); s.sp0 = sp
    us = property(lambda s: s.cy / MHZ)
    def bad(s, u, acc, a, n, v, d): s.dead = f"unmapped {a:08x} at {u.reg_read(UC_ARM_REG_PC):08x}"; return False
    def b(s, a, v=None):
        if v is None: return s.u.mem_read(a, 1)[0]
        s.u.mem_write(a, bytes([v]))
    # ---- the wires
    def pin(s, port, n):                                                 # what one pin does: drives 0/1, or pulls: (drive, pull)
        m, p = s.reg[port]; k = m >> 2 * n & 3
        if k == 1: return s.odr[port] >> n & 1, None
        return None, {1: 1, 2: 0}.get(p >> 2 * n & 3)
    def levels(s):
        d6, p6 = s.pin(GPIOA, 6); d7, p7 = s.pin(GPIOA, 7); d5, p5 = s.pin(GPIOA, 5)
        hold = d7 == 0 or (s.wiring == "straight" and d7 == 1)           # PA7 as an output takes hold of green: always when low; when high only if wired straight
        g = s.cam_green
        if hold and g is not None and g != d7: s.fight("green")
        elif hold: g = d7
        if g is None: g = p6 if p6 is not None else 1 if p7 == 1 else 0
        bl = s.cam_blue
        if d5 is not None and bl is not None and d5 != bl: s.fight("blue"); bl = 0
        elif d5 is not None: bl = d5
        if bl is None: bl = 1 if p5 == 1 else 0
        if (g, bl) != s.last_lv[:2]: s.wire.append((s.us, g, bl))
        if g and not s.last_lv[0]: s.edge(6, 1)
        if s.last_lv[0] and not g: s.edge(6, 0)
        if s.x != s.last_lv[2]: s.edge(11, s.x)
        if s.nikon != s.last_lv[3]: s.edge(0, s.nikon)
        s.last_lv = (g, bl, s.x, s.nikon); return s.last_lv
    def fight(s, who):
        if s.clash_at is None: s.clash_at = s.cy; s.clash_who = who
    def edge(s, n, up):
        r = struct.unpack("<I", s.u.mem_read(EXTI + (8 if up else 0xC), 4))[0]
        if s.reg[GPIOA if n else GPIOB][0] >> 2 * n & 3 == 3: return     # analog: the pin is deaf
        if r >> n & 1 and struct.unpack("<I", s.u.mem_read(EXTI, 4))[0] >> n & 1: s.pr |= 1 << n
    def refresh(s):
        was = s.clash_at; s.clash_at = None; s.levels()
        if was is not None:
            if s.clash_at is None: s.clash = max(s.clash, (s.cy - was) / MHZ); s.log.append((s.us, "CLASH", s.clash_who, (s.cy - was) / MHZ))
            else: s.clash_at = was
    # ---- peripherals
    def read(s, u, acc, a, n, v, d):
        w = lambda x: u.mem_write(a & ~3, struct.pack("<I", x & 0xFFFFFFFF)); r = lambda x: struct.unpack("<I", u.mem_read(x, 4))[0]
        if a == GPIOA + 0x10: g, bl, x, nk = s.levels(); w(g << 6 | (bl if s.blue_reads else 1) << 5 | x << 11 | (s.odr[GPIOA] & 0x8000 if s.reg[GPIOA][0] >> 30 & 3 == 1 else 0x8000 if getattr(s, "main_wake", 0) else 0))
        elif a == GPIOB + 0x10: w(s.nikon | (0 if s.ready else 1) << 6)
        elif a == EXTI + 0x14: w(s.pr)
        elif a in (GPIOA + 0x14, GPIOB + 0x14): w(s.odr[a & ~0x3FF])
        elif a == 0x40021000: x = r(a); w(x & ~0x02020002 | (x & 0x01010001) << 1)
        elif a == 0x40021004: x = r(a); w(x & ~0xC | (x & 3) << 2)
        elif a in (0x40021020, 0x40021024, 0x40021034): x = r(a); w(x & ~2 | (x & 1) << 1)
        elif a == 0x4000280C: w(0xFFFFFFFF & ~0x400)                     # RTC: every flag ready
        elif a == 0x40002010: w(1 if s.isr == 19 else 0)
        elif a == 0x40013008: w(2)
        elif a == 0x4000300C: w(0)
    def write(s, u, acc, a, n, v, d):
        port = a & ~0x3FF; o = a & 0x3FF
        if port in s.odr:
            if o == 0: s.reg[port][0] = v & 0xFFFFFFFF
            elif o == 0xC: s.reg[port][1] = v & 0xFFFFFFFF
            elif o == 0x14: s.odr[port] = v & 0xFFFF
            elif o == 0x18: s.odr[port] = (s.odr[port] | v & 0xFFFF) & ~(v >> 16 & ~v & 0xFFFF)
            elif o == 0x28: s.odr[port] &= ~v
            if port == GPIOB and o in (0x18, 0x28, 0x14):
                q = s.odr[GPIOB] >> 7 & 1
                if not s.burn or s.burn[-1][1] != q: s.burn.append((s.us, q))
            if port == GPIOA: s.refresh()
        elif a == EXTI + 0x14: s.pr &= ~v
        elif a == EXTI + 0x10: s.pr |= v
        elif a == 0xE000E100: s.nvic |= v
        elif a == 0xE000E180: s.nvic &= ~v
        elif a == 0x40002000 and v & 1 and s.next_tick is None: s.next_tick = s.cy + 200 * MHZ
    # ---- the main chip, byte by byte
    def packet(s):
        p = [0] * 25; p[0] = 0xD0; p[1] = s.rest; p[3] = s.mode; p[6] = 1; p[7] = s.picked if s.mode == 0 else 0; p[8] = s.comp & 255 if p[7] else 0; p[9] = 0x10; p[0xF] = 0x10; p[0xB] = 80
        p[24] = 0xD1 + sum(p[1:24]) & 255; return p
    def talk(s, out):
        if s.link is None or s.us - s.link["t"] > 900: s.link = dict(got=[], t=s.us, reply=s.packet()); s.links.append([s.us, s.us])
        k = s.link; k["got"].append(out); k["gap"] = max(k.get("gap", 0), s.us - k["t"]); k["t"] = s.us; s.links[-1][1] = s.us; g = k["got"]; f = g[0]; r = 0xFF
        if f == 0xD0:
            r = k["reply"][len(g) - 1] if len(g) <= 25 else 0xFF
            if len(g) == 25: r = k["reply"][24]; s.settings += 1 if k["gap"] < 500 else 0; r = r if k["gap"] < 500 else r ^ 0x55; s.link = None       # the main chip gives up a byte after 0.5 ms: then the sum is wrong
        elif f == 0xB0:
            if len(g) == 26:
                good = k["gap"] < 500 and g[24] == 0xB1 + sum(g[1:24]) & 255; r = 0xB0 if good else 0
                if good: s.sent.append((s.us, bytes(g[:24])))
                s.link = None
        elif f == 0xE0:                                                  # stock's start-up check that the right main chip is there: its code 0x0801C78A
            if len(g) == 9: r = sum(g[:7]) & 255 ^ ~sum(bit for i, m, bit in ((1, 1, 1), (2, 8, 2), (2, 0x80, 4), (3, 2, 8), (4, 0x40, 16), (5, 4, 32), (5, 0x20, 64), (6, 8, 128)) if g[i] & m) & 255; s.link = None
        elif f == 0xC7 and len(g) == 4: r = 0xC7; s.link = None
        elif f != 0xC7: s.log.append((s.us, "LINK", f)); r = f; s.link = None if len(g) > 3 else s.link
        return r
    # ---- one stretch of code without a branch at a time
    BYTE = (0x08004A64, 0x08004AD8); WAITS = {0x08005FA0: 17, 0x08005FC0: 17, 0x08006000: 17}; IDLE = (0x0800643E, 0x08002DAC)
    def hooks(s):
        u = s.u; u.hook_add(UC_HOOK_BLOCK, s.block); u.hook_add(UC_HOOK_MEM_READ, s.read, begin=0x40000000, end=0xEFFFFFFF); u.hook_add(UC_HOOK_MEM_WRITE, s.write, begin=0x40000000, end=0xEFFFFFFF); u.hook_add(UC_HOOK_MEM_UNMAPPED, s.bad)
        for a in s.BYTE + s.IDLE + tuple(s.WAITS): u.hook_add(UC_HOOK_CODE, s.special, begin=a, end=a)
    def special(s, u, a, n, d):
        if a in s.BYTE: s.jump = ("byte", u.reg_read(G[0]) & 255)
        elif a in s.WAITS:
            if u.reg_read(G[0]) & 0xFFFF <= 3: return
            s.jump = ("wait", s.WAITS[a])
        else: s.jump = ("idle", a)
        u.emu_stop()
    def block(s, u, a, n, d):
        if s.prev is not None: pa, pn, pc = s.prev; s.cy += pc + (2 if a != pa + pn else 0)
        c = s.C.get((a, n))
        if c is None:
            c = 0; o = a - bn.AUX_RUN; e = o + n
            while 0 <= o < e and o < 0x8000: op, op2 = struct.unpack_from("<HH", s.code + b"\0\0", o); c += cost(op, op2); o += 4 if op >> 11 in (29, 30, 31) else 2
            s.C[a, n] = c = c - (2 if o >= 2 and struct.unpack_from("<H", s.code, max(0, e - 2))[0] >> 11 == 28 else 0)     # an unconditional b is always taken: its 3 cycles come from the jump
        s.prev = (a, n, c)
        if (s.cy >= s.due or s.pr & ~s.seen) and s.jump is None: s.jump = ("poll", 0); s.prev = None; u.emu_stop()
    def soon(s):                                                         # the next thing that will happen by itself
        t = [s.end]
        if s.next_tick is not None and not s.asleep: t.append(s.next_tick)
        if s.events: t.append(s.events[0][0])
        return min(t)
    def pending(s):
        if s.pr & 1: return 5
        if s.pr & 0xFFF0: return 7
        if s.next_tick is not None and s.cy >= s.next_tick and not s.asleep: return 19
    def enabled(s, n): return s.nvic >> n & 1
    def at(s, us, **kw): s.events.append((int(us * MHZ), kw)); s.events.sort(key=lambda e: e[0])
    def happen(s):
        while s.events and s.cy >= s.events[0][0]:
            for k, v in s.events.pop(0)[1].items(): v(s) if callable(v) else setattr(s, k, v)
            s.refresh()
    def run(s, until, stop=None):                                        # until = time in us
        u = s.u; s.end = int(until * MHZ); pc = u.reg_read(UC_ARM_REG_PC)
        while s.cy < s.end and not s.dead and not (stop and stop(s)):
            s.happen(); n = s.pending()
            if n is not None and not s.isr and u.reg_read(UC_ARM_REG_PRIMASK) == 0 and s.enabled(n):
                s.stack.append([u.reg_read(r) for r in G]); s.stack[-1][15] = pc; s.isr = n
                if n == 19: s.next_tick += 200 * MHZ * max(1, -(-(s.cy - s.next_tick + 1) // (200 * MHZ)))
                u.reg_write(UC_ARM_REG_SP, (u.reg_read(UC_ARM_REG_SP) - 32) & ~7); u.reg_write(UC_ARM_REG_LR, STOP | 1); s.cy += 16
                pc = struct.unpack_from("<I", s.code, 4 * IRQ[n])[0] & ~1; s.t_isr = s.cy; s.prev = None
            s.due = s.soon(); s.jump = None; s.seen = s.pr if n is not None else 0
            if n is not None: s.due = max(s.due, s.cy + 40)              # masked or nested: look again soon
            try: u.emu_start(pc | 1, STOP if s.isr else 0, count=0)
            except UcError as e: s.dead = s.dead or f"{e} at {u.reg_read(UC_ARM_REG_PC):08x}"; break
            pc = u.reg_read(UC_ARM_REG_PC) & ~1; j = s.jump
            if pc == STOP and s.isr:
                s.log.append((s.us, "ISR", s.isr, (s.cy - s.t_isr) / MHZ)); r = s.stack.pop(); [u.reg_write(x, v) for x, v in zip(G, r)]; pc = r[15] & ~1; s.isr = 0; s.prev = None; s.cy += 16; continue
            if j is None: s.dead = s.dead or f"ran off at {pc:08x}"; break
            if j[0] in ("byte", "wait"):
                if j[0] == "byte": u.reg_write(G[0], s.talk(j[1])); s.cy += 55 * MHZ
                else:
                    k = u.reg_read(G[0]) & 0xFFFF; t = max(s.cy, s.due) if s.due < s.cy + (k - 1) * j[1] else s.cy + (k - 1) * j[1]; did = max(1, (t - s.cy) // j[1]); did = min(did, k - 1); s.cy += did * j[1]; u.reg_write(G[0], k - did)
                    s.prev = None
                    if k - did > 3 or s.pr: continue
                    s.waits_off = 1; continue
                pc = u.reg_read(UC_ARM_REG_LR) & ~1; s.prev = None
            elif j[0] == "idle":
                if j[1] == 0x08002DAC:                                   # wfi: the clock stops until a wire moves
                    s.asleep = True
                    while not s.pr and s.events and s.cy < s.end: s.cy = max(s.cy, min(s.end, s.events[0][0])); s.happen()
                    if not s.pr: s.cy = s.end; s.asleep = True; u.reg_write(UC_ARM_REG_PC, pc | 1); break
                    s.asleep = False; s.next_tick = s.cy + 200 * MHZ if s.next_tick is not None else None; pc += 2; s.prev = None
                elif not s.b(0x20000220) and not s.pr: s.cy = max(s.cy, s.soon()); s.prev = None; s.step_over(pc); pc = u.reg_read(UC_ARM_REG_PC) & ~1
                else: s.step_over(pc); pc = u.reg_read(UC_ARM_REG_PC) & ~1
            u.reg_write(UC_ARM_REG_PC, pc | 1)
        u.reg_write(UC_ARM_REG_PC, pc | 1); return s
    def step_over(s, pc): s.u.reg_write(G[0], 0); s.u.reg_write(UC_ARM_REG_PC, (pc + 2) | 1); s.cy += 1       # 0x0800643E is movs r0, #0

_boot = {}
def booted(img=None, **kw):
    """A chip half a second after power-on, a camera's quiet clock line on its foot: made once per kind, then copied."""
    img = NEW if img is None else img; k = (id(img), tuple(sorted(kw.items())))
    if k not in _boot: s = Shoe(img, **kw); s.cam_green = 0; s.run(500000); _boot[k] = s
    a = _boot[k]; s = Shoe(img, **kw)
    for m, n in ((0x20000000, 0x2000), (0x40000000, 0x30000), (0x48000000, 0x2000), (0xE000E000, 0x1000)): s.u.mem_write(m, bytes(a.u.mem_read(m, n)))
    for r in G + [UC_ARM_REG_PRIMASK]: s.u.reg_write(r, a.u.reg_read(r) | (r == UC_ARM_REG_PC))
    for n, v in a.__dict__.items():
        if n not in ("u", "code", "img", "C"): s.__dict__[n] = copy.deepcopy(v)
    s.C = a.C; return s

# ---------- the cameras
def m6_message(iso=0x20, speed=0xD8, kind=0x24, light=0xEF): return bytes((0, iso, 0, kind, 0, 0, 0, speed, light, 0x11))
class M6:
    """An M6 TTL with the timing measured in captures/m6ttl-compensation.npz: message, 56 ms, question, 248 ms, and again. Its blue line only pulls low (idle: let go)."""
    def __init__(s, shoe, start, turns=3, iso=0x20, kind=0x24, drift=1.0):
        s.shoe, s.heard, s.iso = shoe, [], iso; t = start; s.asked = []; shoe.at(0, cam_green=0)
        for _ in range(turns): s.message(t, m6_message(iso, kind=kind), drift); t += 5687 + 57053 * drift; s.ask(t); t += 251664 * drift
        s.finished = t
    def message(s, t, data, drift=1.0):
        h = s.shoe; h.at(t - 36, cam_blue=0); h.at(t, cam_green=1); h.at(t + 159.9, cam_green=0); e = t + 347.0
        for by in data:
            for i in range(8):
                h.at(e, cam_green=1, cam_blue=None if by >> i & 1 else 0); h.at(e + 18.1, cam_green=0); e += 36.15
            e += 344.0
        h.at(e - 344.0 + 5, cam_blue=None)
    def ask(s, t):
        h = s.shoe; got = []; h.at(t, cam_green=1); h.at(t + 99.6, cam_green=0); h.at(t + 126.5, cam_blue=0); e = t + 322.9; h.at(e + 3.1, cam_blue=None)
        for by in range(6):
            for i in range(8): h.at(e, cam_green=1); h.at(e + 18.1 - .4, _=lambda q: got.append(q.levels()[1])); h.at(e + 18.1, cam_green=0); e += 36.15
            e += 398.0 if by in (1, 4) else 380.0
        h.at(e, _=lambda q: s.heard.append((q.us, bytes(sum(got[8 * k + i] << i for i in range(8)) for k in range(6)))))
