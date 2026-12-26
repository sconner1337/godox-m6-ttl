"""Timeline of a capture: python decode.py captures/NAME.npz
C (green) = clock from the camera, B (blue) = data, least significant bit first. A C pulse of ~100 us asks the flash
to send (6 bytes), ~160 us means the camera sends (10 bytes). Other levels longer than 2 ms are listed as they are."""
import sys, numpy as np
z = np.load(sys.argv[1]); rate = float(z["rate"]); at = z["at"] / rate * 1e3; st = z["state"]; T = int(z["n"]) / rate * 1e3
def edges(bit):
    v = (st >> bit) & 1; k = np.flatnonzero(np.diff(v)) + 1; return at[k], v[k]
def lev(bit, t): return int(st[np.searchsorted(at, t, "right") - 1] >> bit & 1)
ev = []; cur = None
tc, vc = edges(3)
for i, t in enumerate(tc):
    if not vc[i]: continue
    d = (tc[i+1] if i + 1 < len(tc) else T) - t
    if .07 < d < .25: cur = [t, d, []]; ev.append((t, "F", cur))
    elif d < .07 and cur is not None: cur[2].append(lev(2, t + d - .001))
    elif d >= 2: ev.append((t, "C", f"C high for {d:.3f} ms"))
for t, v in zip(*edges(0)): ev.append((t, "X", "X LOW (shutter fires)" if not v else "X high again"))
for t, v in zip(*edges(1)): ev.append((t, "A", f"A -> {v}"))
tb, vb = edges(2)
for i, t in enumerate(tb):
    d = (tb[i+1] if i + 1 < len(tb) else T) - t
    if not vb[i] and d >= 2: ev.append((t, "B", f"B low for {d:.3f} ms"))
ev.sort(key=lambda e: e[0]); last = None; rep = 0
for t, k, x in ev:
    if k == "F":
        b = x[2]; by = " ".join(f"{sum(q << j for j, q in enumerate(b[i:i+8])):02X}" for i in range(0, len(b) - 7, 8))
        s = ("flash  -> camera  " if x[1] < .13 else "camera -> flash   ") + by + f"   ({len(b)} bits)"
    else: s = "   ** " + x
    print(f"{t:11.3f} ms  {s}")
