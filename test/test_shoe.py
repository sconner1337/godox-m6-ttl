"""Tests of the Nikon version's new hot-shoe code on the simulated chip (shoe_emu.py), with an M6 TTL, a CLE and a Nikon on the wires. test_shoe.py [PART ...]; without one all parts run side by side. No hardware."""
import os, sys, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__)); PARTS = ["talk", *[f"phase{i}" for i in range(8)], "answers0", "answers1", "answers2", "blind", "other", "shotm6", "shotcle", "shottalk", "stock", "nikon", "leave", "sleep", "restart", "packet", "both"]
if __name__ == "__main__" and not os.environ.get("ONE"):
    from concurrent.futures import ThreadPoolExecutor
    L = []
    def one(x):
        t = time.time()
        try: r = subprocess.run([sys.executable, "-B", os.path.abspath(__file__), x], capture_output=True, text=True, encoding="utf-8", timeout=150, env=dict(os.environ, ONE="1", PYTHONIOENCODING="utf-8")); c, o = r.returncode, r.stdout + r.stderr[-1500:]
        except subprocess.TimeoutExpired as e: c, o = 9, ((e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else e.stdout or "") + "FAIL  no end after 150 s\n"
        s = f"[{x}, {time.time() - t:.0f} s]\n{o}"; print(s, end="", flush=True); L.append((x, c, o))
    with ThreadPoolExecutor(12) as ex: list(ex.map(one, sys.argv[1:] or PARTS))
    bad = [x for x, c, o in L if c or "FAIL" in o]; s = f"shoe: {sum(o.count('PASS  ') for _, _, o in L)} ok, " + ("ALL PASS" if not bad else f"FAILED: {bad}"); print(s); sys.exit(bool(bad))
from shoe_emu import *
what = sys.argv[1]; fails = 0
def ok(c, t):
    global fails; fails += not c; print(("PASS  " if c else "FAIL  ") + t)
UP = 520000                                                              # by then the chip has fetched the settings
def m6(turns=3, start=UP, run=True, **kw):
    ck = {k: kw.pop(k) for k in ("iso", "kind", "drift") if k in kw}; s = booted(**{"picked": 1, **kw}); c = M6(s, start, turns, **ck)
    s.clash = 0; s.clash_at = None
    if run: s.run(c.finished + 230000)
    return s, c
def flag(s): return (s.sent[-1][1][0x17], s.sent[-1][1][0x16]) if s.sent else None
def alive(s): return s.dead is None
GOOD = bytes.fromhex("306000140000")
if what == "talk":
    s, c = m6(6); H = [h for _, h in c.heard]; ok(alive(s) and H == [GOOD] * 6, f"six turns with the M6: it hears {[h.hex(' ') for h in H]}")
    ok(flag(s) == (0xA5, 0x20), f"main chip told: M6 TTL here, film speed code 0x20 (ISO 400): {flag(s) and [hex(x) for x in flag(s)]}"); ok(s.clash < 4, f"never two sides driving a wire against each other for longer than {s.clash:.1f} us {[l for l in s.log if l[1] == 'CLASH'][:3]}")
    ok(bytes(s.u.mem_read(0x20000b10, 10)) == m6_message(), "the camera's ten bytes read right"); L = max(l[3] for l in s.log if l[1] == "ISR"); ok(L < 6500, f"longest interrupt {L:.0f} us"); torn = [round(b - a) for a, b in s.links if b - a > 3000]; ok(not torn, f"{len(s.links)} exchanges with the main chip, none torn apart {torn}")
elif what.startswith("phase"):                                           # the camera's clock against ours: every relation to the 200 us round and the 200 ms exchange
    n = int(what[5:]); bad = []; k = 0; first = 0
    for i in range(6):
        off = (n * 6 + i) * 8354.6; s, c = m6(4, start=UP + off, drift=1 + (i % 3 - 1) * .002); H = [h for _, h in c.heard]; k += 4
        if s.clash > 5 or not alive(s) or H[1:] != [GOOD] * 3: bad.append((round(off), [h.hex() for h in H], round(s.clash, 1), s.dead))
        first += H[0] != GOOD
    ok(not bad, f"{k} turns at 6 different moments, camera 0.2 % fast to 0.2 % slow: every answer from the second turn on is right, {first} first ones missed"); print(*bad[:5], sep="\n" if bad else "")
elif what.startswith("answers"):
    bad = []; q = int(what[-1])
    for v in range(-18, 19, 2)[q::3]:
        s, c = m6(1, comp=v); w = bytes((0x30, 0x60, (0x20 | v) if v > 0 else -v, 0x14, 0, 0)); bad += [] if c.heard and c.heard[0][1] == w else [(v, c.heard)]
    ok(not bad, f"compensation -3 to +3 in thirds, a third of the values: right in the answer's third byte {bad[:3]}")
    if q: sys.exit(bool(fails))
    s, c = m6(2, ready=0); ok([h for _, h in c.heard] == [bytes.fromhex("304000140000")] * 2, "still charging: 30 40, not ready")
    s, c = m6(2, comp=100); ok(c.heard[1][1] == GOOD, "nonsense compensation: sent as 0")
elif what == "blind":
    s, c = m6(3, blue_reads=False); ok([h for _, h in c.heard][1:] == [GOOD] * 2 and flag(s) == (0xA5, 0), f"if the flash can't read the M6's data line at all: it still answers and still says M6, only without film speed {[h.hex() for _, h in c.heard]} {flag(s)}")
    s, c = m6(3, wiring="straight"); ok([h for _, h in c.heard] == [GOOD] * 3 and s.clash < 5, f"PA7 wired straight to the contact: the same, clash {s.clash:.1f} us")
elif what == "other":
    s, c = m6(3, kind=0x2E); n = [h for _, h in c.heard]; ok(alive(s) and flag(s) == (0, 0) and all(h != GOOD for h in n), f"another Leica type (0x2E): not answered, no film flag {[h.hex() for h in n]}")
    s = booted(picked=1); s.at(0, cam_green=0); s.run(1200000); ok(flag(s) is None or flag(s) == (0, 0), "M6 picked, camera silent: no film flag")
    s = booted(picked=1); [s.at(UP + k * 3000, cam_green=1) or s.at(UP + k * 3000 + w, cam_green=0) for k, w in enumerate((5, 18, 25, 300, 1500, 2500))]; s.run(1200000); ok(alive(s) and s.b(0x20000b01) == 0 and s.b(0x20000b03) == 0 and not s.clash, "stray pulses of 5 to 2500 us: ignored")
def shoot(s, x, green=None, high=2600, spike=None, low=43000):
    s.at(x, x=0); s.at(x + low, x=1)
    if green is not None: s.at(x + green, cam_green=1); s.at(x + green + high, cam_green=0)
    if spike: s.at(x + spike, cam_green=1); s.at(x + spike + 2.0, cam_green=0)
def held(s, x):                                                          # from when to when the burn line to the main chip was low, us after X
    b = [(t - x, q) for t, q in s.burn if t >= x - 1]; lo = next((t for t, q in b if q == 0), None); hi = next((t for t, q in b if q and lo is not None and t > lo), None); n = sum(q == 0 for _, q in b); return lo, hi, n
if what == "shotm6":
    for g in (45, 130, 155, 245, 1215, 2700):
        s, c = m6(2, run=False); x = c.finished + 4000; shoot(s, x, g); s.run(x + 60000); lo, hi, n = held(s, x); ok(alive(s) and n == 1 and lo < 45 and 0 <= hi - max(g, lo) < 6, f"stop {g} us after X: burn line low at {lo:.0f}, let go {hi - g:+.1f} us after the stop, once")
    s, c = m6(2, run=False); x = c.finished + 4000; shoot(s, x); s.run(x + 60000); lo, hi, n = held(s, x); ok(3200 < hi - lo < 5000 and n == 1, f"no stop: let go after {hi - lo:.0f} us (the main chip ends the burst at 2990)")
    s, c = m6(2, run=False); x = c.finished + 4000; shoot(s, x, 900, spike=300); s.run(x + 60000); lo, hi, n = held(s, x); ok(0 <= hi - 900 < 6, f"a 2 us spike at 300 us is no stop (let go at {hi:.0f})")
    s, c = m6(2, run=False); x = c.finished + 4000; shoot(s, x, 300); s.at(x + 1500, x=1); s.at(x + 1600, x=0); s.run(x + 60000); ok(held(s, x)[2] == 1, "the X contact bounces: still one shot")
    s = booted(picked=1); s.at(0, cam_green=0); shoot(s, UP + 300000, 300); s.run(UP + 380000); lo, hi, n = held(s, UP + 300000); ok(4900 < hi - lo < 5700, f"M6 picked but the camera has never spoken: line held {hi - lo:.0f} us as in stock (the main chip then gives its stock 26 us)")
elif what == "shotcle":
    for g in (160, 245, 1215):
        s = booted(picked=2); s.at(0, cam_green=0); x = UP + 300000; shoot(s, x, g); s.run(x + 60000); lo, hi, n = held(s, x); ok(alive(s) and flag(s) == (0xC1, 0) and 0 <= hi - g < 6 and n == 1, f"CLE, stop {g} us after X: let go {hi - g:+.1f} us after it")
    s = booted(picked=2); s.at(0, cam_green=0); x = UP + 300000; shoot(s, x); s.run(x + 60000); lo, hi, n = held(s, x); ok(3200 < hi - lo < 5000, f"CLE, no stop: let go after {hi - lo:.0f} us")
    s = booted(picked=2); s.at(0, cam_green=1); s.run(1300000); ok(not s.sent or flag(s)[0] != 0xC1, f"CLE picked, stop contact stuck high: never 'ready' {flag(s)}"); x = 1310000; shoot(s, x); s.run(x + 60000); lo, hi, n = held(s, x); ok(100 <= hi - lo < 130, f"and a shot is let go after {hi - lo:.0f} us")
    s = booted(picked=2); s.run(1300000); ok(flag(s) == (0xC1, 0), "nothing on the stop contact: counts as ready, as on the Leica version (can't be told from a CLE at rest)")
elif what == "shottalk":
    bad = []; T = []                                                     # the shutter opens in the middle of the M6's own message or answer
    for d in (20, 90, 170, 330, 700, 2000, 4000, 5600, 62740 + 20, 62740 + 110, 62740 + 340, 62740 + 1500, 62740 + 3900):
        s, c = m6(3, run=False); x = c.finished - 251664 - 62740 + d; s.events = [e for e in s.events if e[0] < x * MHZ or not ({"cam_green", "cam_blue"} & set(e[1]))]; s.at(x, cam_green=0, cam_blue=None); shoot(s, x, 400); s.run(x + 60000); lo, hi, n = held(s, x); T.append(lo and round(lo)); bad += [] if alive(s) and lo is not None and lo < 60 and hi is not None and 0 <= hi - 400 < 6 and n == 1 else [(d, lo, hi, n, s.dead)]
    ok(not bad, f"X falls in the middle of the M6's message or answer, 13 moments: never lost, burn line low after {min(t for t in T if t)}-{max(t for t in T if t)} us, stop obeyed {bad[:4]}")
def trace(img, drive, until, new=booted, **kw):                          # what every pin of the foot, the burn line and the ready line does: (time, mode, pull, level) at each change, pin by pin
    s = new(img, **kw); drive(s); P = {(p, n): [] for p, n in ((GPIOA, 5), (GPIOA, 6), (GPIOA, 7), (GPIOA, 11), (GPIOB, 0), (GPIOB, 6), (GPIOB, 7))}
    def note(u, a, ad, n, v, d):
        s.write(u, a, ad, n, v, d); port = ad & ~0x3FF
        for (p, q), L in P.items():
            if p == port: x = (s.reg[p][0] >> 2 * q & 3, s.reg[p][1] >> 2 * q & 3, s.odr[p] >> q & 1); L.append((s.us, x)) if not L or L[-1][1] != x else None
    s.u.hook_add(UC_HOOK_MEM_WRITE, note, begin=GPIOA, end=GPIOB + 0x3FF); s.run(until); return s, P
def alike(P, Q):                                                         # the same changes in the same order on every pin; the largest time difference
    if any([x for _, x in P[k]] != [x for _, x in Q[k]] for k in P): return False, {(hex(k[0]), k[1]): (len(P[k]), len(Q[k])) for k in P if [x for _, x in P[k]] != [x for _, x in Q[k]]}
    return True, round(max((abs(a[0] - b[0]) for k in P for a, b in zip(P[k], Q[k])), default=0))
size = lambda P: sum(map(len, P.values()))
if what == "stock":
    for name, mode, drive in (("TTL, old camera, two shots", 0, lambda s: (s.at(0, cam_green=0), shoot(s, 700000, 300), shoot(s, 900000))), ("M, three shots", 1, lambda s: [shoot(s, 700000 + 90000 * k) for k in range(3)]), ("Multi, an M6 on the shoe", 2, lambda s: M6(s, UP, 3)), ("TTL, an M6 on the shoe", 0, lambda s: (M6(s, UP, 3), shoot(s, 1450000, 200)))):
        (A, P), (B, Q) = trace(STOCK, drive, 1500000, mode=mode), trace(NEW, drive, 1500000, mode=mode); e, d = alike(P, Q); extra = [x for _, x in B.sent if x not in [y for _, y in A.sent]]
        ok(alive(A) and alive(B) and e and d < 60 and size(P) > 8 and len(extra) <= 1 and all(x[0x17] not in (0xA5, 0xC1) for x in extra), f"M6 and CLE not picked, {name}: all {size(P)} pin changes as stock, within {d} us; one more status after power-on: {len(extra)}")
elif what == "nikon":
    seen = {}
    def drive(s):                                                        # a digital Nikon wakes (4th pin high), pulls the data line low to start a message now and then, fires, sleeps
        s.at(600000, nikon=1); [(s.at(650000 + 20000 * k, cam_green=0), s.at(650000 + 20000 * k + 400, cam_green=None)) for k in range(6)]; shoot(s, 800000); s.at(990000, _=lambda q: seen.__setitem__("then", (q.b(0x20000b00), q.b(0x20000232)))); s.at(1000000, nikon=0)
    (A, P0) = trace(STOCK, drive, 1500000)
    for p in (0, 1, 2):
        (B, Q) = trace(NEW, drive, 1500000, picked=p); e, d = alike(P0, Q)
        if p == 0: ok(e and d < 60 and size(P0) > 40, f"digital Nikon, nothing picked: all {size(P0)} pin changes as stock, within {d} us")
        else:
            w = lambda P, a, b: {k: [x for t, x in L if a < t < b] for k, L in P.items()}; same = w(P0, 640000, 990000) == w(Q, 640000, 990000)
            ok(alive(B) and same and seen["then"] == (0, 1) and B.b(0x20000b00) == p, f"digital Nikon although {'M6' if p == 1 else 'CLE'} is picked: from 40 ms after it wakes every pin does what stock does ({same}, {seen['then']}); when it is gone the film mode is back")
    s = booted(picked=1); c = M6(s, UP, 4); [(s.at(UP + 100000 * k + 40000, nikon=1), s.at(UP + 100000 * k + 40000 + 900, nikon=0)) for k in range(3)]; s.run(c.finished); ok([h for _, h in c.heard] == [GOOD] * 4, "spikes of 0.9 ms on the 4th pin do not end the M6 mode")
elif what == "leave":
    regs = lambda s: {n: (hex(s.reg[GPIOA][0] & 0xFC00), hex(s.reg[GPIOA][1] & 0xFC00), hex(struct.unpack('<I', s.u.mem_read(EXTI + o, 4))[0] & 0x40)) for n, o in (("imr", 0), ("rtsr", 8), ("ftsr", 12))}
    A = booted(STOCK); A.at(0, cam_green=0); A.run(1900000)
    for p in (1, 2):
        s = booted(picked=p); s.at(0, cam_green=0); s.at(900000, picked=0); s.run(1900000); ok(alive(s) and regs(s) == regs(A) and s.b(0x20000b00) == 0 and flag(s)[0] not in (0xA5, 0xC1), f"{'M6' if p == 1 else 'CLE'} picked, then plain TTL: pins, pulls and interrupts as in stock again, flag gone")
    s = booted(picked=1); c = M6(s, UP, 2); s.at(c.finished + 5000, picked=2); s.run(c.finished + 700000); f1 = flag(s); s.picked = 1; s.run(c.finished + 1400000); ok(f1 == (0xC1, 0) and flag(s) == (0, 0), f"M6 > CLE > M6 without a new word from the camera: flags {f1}, {flag(s)}")
elif what == "sleep":
    s = booted(picked=1); c = M6(s, UP, 1); s.at(c.finished, rest=1); s.run(c.finished + 900000); down = s.asleep; at = s.us; s.rest = 0; d = M6(s, at + 50000, 5); s.run(d.finished + 200000); H = [h for _, h in d.heard]; k = next((i for i, h in enumerate(H) if h == GOOD), None); ok(down and alive(s) and k is not None and k <= 4 and H[k:] == [GOOD] * (5 - k), f"asleep: {down}. The M6's meter wakes it, right answers from turn {None if k is None else k + 1} on {[h.hex() for h in H]}")
    s = booted(picked=2); s.at(0, cam_green=0); s.at(700000, rest=1); s.run(1700000); down = s.asleep; s.rest = 0; s.at(1750000, nikon=1); s.at(1751000, nikon=0); s.run(2900000); ok(down and alive(s) and s.b(0x20000272) == 0 and s.reg[GPIOA][1] & 0xFC00 == 0xA400, "CLE: sleeps, wakes by stock's own contact, film pins back")
    def nap(s): s.at(700000, rest=1)
    (A, P), (B, Q) = trace(STOCK, nap, 2500000), trace(NEW, nap, 2500000); e, d = alike(P, Q); ok(e and A.asleep and B.asleep and size(P) > 5, f"nothing picked: goes to sleep as stock, all {size(P)} pin changes, within {d} us")
elif what == "restart":
    (A, P), (B, Q) = trace(STOCK, lambda s: s.at(0, cam_green=0), 700000, new=Shoe), trace(NEW, lambda s: s.at(0, cam_green=0), 700000, new=Shoe); e, d = alike(P, Q); ok(e and size(P) > 10 and A.settings == B.settings, f"power-on, nothing picked: all {size(P)} pin changes as stock, within {d} us")
    s = Shoe(picked=0); s.run(1500000); ok(s.sent and s.sent[0][1][0x17] not in (0xA5, 0xC1), f"after a restart the true status goes out once, {s.sent[0][0] / 1000:.0f} ms after power-on"); n = len(s.sent); s.run(2500000); ok(len(s.sent) == n, "and then no more without a change")
    bad = 0
    for j in (0, 0xFF, 1): s = Shoe(picked=0); s.u.mem_write(0x20000af0, bytes([j]) * 0x100); s.run(900000); bad += not alive(s) or s.b(0x20000b00) != 0
    ok(not bad, "whatever our memory holds at power-on"); s = Shoe(picked=1); c = M6(s, UP, 5); low = [1 << 30]; s.u.hook_add(UC_HOOK_MEM_WRITE, lambda u, a, ad, n, v, d: low.__setitem__(0, min(low[0], ad)) if u.reg_read(UC_ARM_REG_SP) - 4 <= ad else None, begin=0x200006f0, end=0x20000aef); s.run(c.finished); ok(low[0] > 0x20000700, f"deepest stack use {0x20000af0 - low[0]} bytes of the 1024 stock reserves")
if what == "packet":                                                     # the real main chip builds the settings; its own code, from after the reset to the check sum
    import test_nikon_main as ported; f = ported.emu(); out = []
    for mode, pick, comp in ((0, None, 6), (0, f.M6, 0), (0, f.M6, 6), (0, f.M6, 250), (0, f.CLE, 4), (1, None, 0), (2, None, 0)):
        for img in (f.STOCK, f.NEW):
            b = f.Flash(img).go(mode, pick if img is f.NEW else None); b.poke(f.COMP, comp); u = b.u; keep = [u.reg_read(r) for r in f.boot.REGS]; ram = bytes(u.mem_read(0x20000000, 0x20000)); sp = (keep[13] - 0x200) & ~7; u.mem_write(sp, b"\0" * 0x60)
            u.reg_write(UC_ARM_REG_SP, sp); u.reg_write(UC_ARM_REG_R9, 0); u.emu_start(0x0801C276 | 1, 0x0801C418, count=20000); p = bytes(u.mem_read(sp, 24)); u.mem_write(0x20000000, ram); [u.reg_write(r, v) for r, v in zip(f.boot.REGS, keep)]; out.append((mode, pick, comp, p))
    good = True
    for (mode, pick, comp, a), (_, _, _, p) in zip(out[::2], out[1::2]):
        w = {None: 0, f.M6: 1, f.CLE: 2}[pick]; same = a[:6] == p[:6] and a[8:23] == p[8:23] and a[6:8] == b"\0\0"; g = same and p[6] == w and p[7] == (comp if w else 0) and p[23] == 0xD1 + sum(p[:23]) & 255; good &= g
        if not g: print("     ", mode, pick, comp, a.hex(" "), "|", p.hex(" "))
    ok(good, f"settings packet from the real main chip, {len(out) // 2} settings: bytes 7 and 8 = what is picked and the compensation, all others and the check sum as they should be")
elif what == "both":                                                     # one chip's burn line into the other chip's firing code
    os.environ["M6MODE"] = hex(0x364D5F4E); sys.argv = ["x", "none"]; import types, test_nikon_main as ported
    t = ported.moved("test_firing.py").replace("from patched import L as bt", "from patched import N as bt").replace("os.path.abspath(__file__)", repr(os.path.join(HERE, "test_firing.py"))); m = types.ModuleType("fire"); exec(compile(t, "test_ttlpatch (Nikon)", "exec"), m.__dict__)
    for g in (0, 40, 75, 130, 155, 245, 1215, None):
        s, c = m6(2, run=False); x = c.finished + 4000; shoot(s, x, g); s.run(x + 60000); lo, hi, n = held(s, x); on, off, main = m.fire(m.NEW, hi, on_at=lo, film=flag(s)[0], fn=0x08010210, t0=lo + .3)
        if g is not None and g < 90: ok(on is None or 0 <= off - g < 60, f"both chips, M6, stop {g} us after X: " + ("the tube stays dark" if on is None else f"burst {off - on:.0f} us"))
        else: ok(on is not None and main.clean and (0 <= off - g < 6 if g else 2950 < off - on < 3050), f"both chips, M6, " + (f"stop {g} us after X: tube on {on:.0f}, off {off - g:+.1f} us after the stop" if g else f"no stop: full burst, {off - on:.0f} us"))
    s = booted(picked=1); s.at(0, cam_green=0); x = UP + 300000; shoot(s, x, 300); s.run(x + 60000); lo, hi, n = held(s, x); on, off, main = m.fire(m.NEW, hi, on_at=lo, film=(flag(s) or (0,))[0], fn=0x08010210, t0=lo + .3); ok(off - on < 30, f"M6 picked but it has never spoken: {off - on:.0f} us, the stock spark")
sys.exit(bool(fails))
