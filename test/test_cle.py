"""Emulator tests of the CLE mode (Leica version). test_cle.py [PART]; without one all parts run side by side. No hardware."""
import os, sys, io, contextlib, subprocess, struct, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.dont_write_bytecode = True
PARTS = ("shoe", "fire", "wrong", "status")
if len(sys.argv) < 2:
    ps = [subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in PARTS]
    out = [q.communicate()[0] for q in ps]; print("".join(out)); bad = [x for x, q, o in zip(PARTS, ps, out) if q.returncode or "***" in o]
    print(f"{sum(o.count('  ok  ') for o in out)} ok, " + ("ALL PASS" if not bad else f"FAILED: {bad}")); sys.exit(bool(bad))
what = sys.argv[1]; sys.path[:0] = [HERE]
CLE, M6, M7, NONE = 0x454C435F, 0x364D5F4E, 0x374D5F4E, 0
def ok(c, t): print(("  ok  " if c else "  *** ") + t)
def chips(word):                                                    # the firing-path emulator of test_firing.py with this mode picked
    os.environ["M6MODE"] = hex(word); keep = sys.argv; sys.argv = ["x", "none"]
    sp = importlib.util.spec_from_file_location("t", os.path.join(HERE, "test_firing.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); sys.argv = keep; return m
if what == "shoe":
    t = chips(CLE)
    for g in (160, 200, 283, 612, 1195, 2700):                      # the CLE's own times, measured on 25 December
        on, off, m, h = t.both(t.NEW, g, cam=0); ok(on and m.clean and 0 <= off - g < 5, f"CLE picked, green {g} us after X: tube on {on:.0f}, off {off - g:+.1f} us after green, heat step {h}")
    on, off, m, h = t.both(t.NEW, None, cam=0); ok(2950 < off - on < 3000 and m.clean and h == [100], f"no stop at all: {off - on:.0f} us = full power, then off")
    for g in (0, 60, 120): on, off, m, h = t.both(t.NEW, g, cam=0); ok(on is not None and off - on < 60 and m.clean, f"green {g} us after X, earlier than the CLE ever was: a pop of {off - on:.0f} us, no more")
    lo, hi, c = t.shot(t.NEW, 0, 0, 900, blip=300); ok(0 <= hi - 900 < 5, "a 2 us spike on green does not stop it")
    same = all(t.reply(t.NEW, m, 0, y)[:3] == t.reply(t.STOCK, m, 0, y)[:3] for m in (0, 1, 2) for y in (0, 1)); ok(same, "reply bytes for a silent camera: as stock")
elif what == "fire":
    t = chips(CLE); s = t.fire(t.STOCK, None); base = s[1] - s[0]
    for f in (0, 0xA5, 0xA7, 0xC0, 0xFF): on, off, c = t.fire(t.NEW, None, film=f); ok(abs(off - on - base) < 1 and c.clean, f"CLE picked, flag {f:02X}: {off - on:.1f} us, stock {base:.1f}")
    for wl in (1, 2, 3, 4):
        c = t.Chip(t.NEW, "main"); c.b(0x200003D8, wl); on, off, c = t.fire(t.NEW, None, film=0xC1, c=c); ok(on is None or off - on < 28, f"CLE picked, wireless {wl}: " + ("no flash here" if on is None else f"{off - on:.1f} us"))
    on, off, c = t.fire(t.NEW, 1e9, film=0xC1, shoe=0); ok(off - on < 28, f"CLE picked, TEST button: {off - on:.1f} us")
    on, off, c = t.fire(t.NEW, 1e9, film=0xC1, wide=1); ok(480 < off - on < 500, f"CLE picked, wide panel, no stop: {off - on:.0f} us")
    on, off, c = t.fire(t.NEW, 1e9, film=0xC1, fn=0x08010448, heat_real=True); on2, _, c = t.fire(t.NEW, 1e9, film=0xC1, fn=0x08010448, heat_real=True, c=c, again=True); ok(on is not None and on2 is None, "a second trigger right behind a full burst stays dark")
    c = t.Chip(t.NEW, "main"); n = 0; err = []
    while n < 80 and c.b(0x200005CE) == 0: c.u.mem_write(0x2001FA00, bytes(4)); t.fire(t.NEW, 1e9, film=0xC1, heat_real=True, c=c); n += 1; err += [l for l in c.log if l[1] in ("ERROR", "UNMAPPED")]
    ok(c.b(0x200005CE) == 1 and not err, f"overheat lock closes after {n} full CLE bursts without a pause")
elif what == "wrong":
    for word, n in ((NONE, "plain TTL"), (M6, "M6 picked"), (M7, "M7 picked")):
        t = chips(word); so = t.both(t.STOCK, None, cam=0)
        for g in (None, 0, 30, 200, 1200): on, off, m, h = t.both(t.NEW, g, cam=0); ok(on is not None and abs((off - on) - (so[1] - so[0])) < 1 and m.clean and not h, f"{n}, silent camera, green {g}: " + ("NO FLASH" if on is None else f"{off - on:.1f} us") + f", stock {so[1] - so[0]:.1f}")
    t = chips(CLE); so = t.both(t.STOCK, None, cam=0x2E)
    for cam in (0x24, 0x25, 0x15, 0x2E, 0x14): on, off, m, h = t.both(t.NEW, None, cam=cam); ok(on is not None and abs((off - on) - (so[1] - so[0])) < 1, f"CLE picked but a camera of type {cam:02X} has talked: {off - on:.1f} us")
    t = chips(M6); on, off, m, h = t.both(t.NEW, 245); ok(0 <= off - 245 < 5, f"M6 picked on the M6 TTL: still off {off - 245:+.1f} us after green")
    for m in (1, 2):
        A, B = t.shot(t.STOCK, m, 0, 300), t.shot(t.NEW, m, 0, 300); ok(abs((A[1] - A[0]) - (B[1] - B[0])) < 3, f"flash mode {('', 'M', 'Multi')[m]}, silent camera: line held {B[1] - B[0]:.0f} us, stock {A[1] - A[0]:.0f}")
elif what == "status":
    t = chips(CLE); c = t.Chip(t.NEW, "aux"); flag = 0; L = []; good = True
    for n, mode, cam, chg in (("silent, TTL", 0, 0, 0), ("nothing new", 0, 0, 0), ("to M", 1, 0, 1), ("next", 1, 0, 0), ("to TTL", 0, 0, 1), ("next", 0, 0, 0), ("M6 TTL talks", 0, 0x24, 0), ("next", 0, 0x24, 0), ("M7 Manual talks", 0, 0x25, 0), ("M7 AUTO talks", 0, 0x15, 0), ("other camera", 0, 0x2E, 0), ("next", 0, 0x2E, 0)):
        s, g = t.status(c, mode, cam, chg); flag = s[0x17] if s else flag; L.append((n, flag, s is not None)); good = good and g
    ok(good and [x[1] for x in L] == [0xC1, 0xC1, 0xC1, 0, 0, 0xC1, 0xA5, 0xA5, 0xA7, 0xA7, 0, 0], "flag over time: " + ", ".join(f"{n} {f:02X}" for n, f, _ in L)); ok(not L[1][2] and not L[7][2] and not L[9][2] and not L[11][2], "sent only when it changes")
    a, b = t.Chip(t.NEW, "aux"), t.Chip(t.STOCK, "aux"); q = []
    for m, ch, g in ((0, 0, 0), (1, 1, 1), (2, 0, 2), (1, 0, 0)):
        x, y = (t.status(k, m, 0, ch, group=g)[0] for k in (a, b)); q.append([i for i in range(24) if x and y and x[i] != y[i]] if x and y else [])
    ok(all(set(d) <= {0x17} for d in q), f"silent camera: only byte 17 of the status differs from stock {q}")
