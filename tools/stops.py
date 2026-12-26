"""python stops.py captures/NAME.npz : for every shot, what the green wire (CLOCK) did from 15 ms before X falls until X rises. A TTL stop = green rises after X."""
import sys, numpy as np
sys.path.insert(0, __file__.replace("\\", "/").rsplit("/", 1)[0]); import wake_timing as w
z = np.load(sys.argv[1]); at, st, r = z["at"].astype(np.int64), z["state"].astype(int), float(z["rate"]); t = at / r * 1e3
X, C = st & 1, (st >> 3) & 1; fr = w.frames(sys.argv[1]); up = np.flatnonzero(np.diff(X) > 0) + 1; n = 0
for i in np.flatnonzero(np.diff(X) < 0) + 1:
    k = up[up > i]; x0 = t[i]; x1 = t[k[0]] if len(k) else t[-1]
    if x1 - x0 < 10: continue                                       # a glitch, not a shot
    n += 1; e = [q for q in np.flatnonzero(np.diff(C)) + 1 if -15 < t[q] - x0 < x1 - x0]
    after = [t[q] - x0 for q in e if C[q] and t[q] >= x0]; before = bool(C[i - 1])
    ans = next((f[3] for f in reversed(fr) if f[2] == "read" and f[0] / 1000 < x0), "-"); cam = next((f[3].split() for f in fr if f[2] == "write" and f[0] / 1000 > x0 + 60 and len(f[3].split()) >= 10), None)
    what = "green ALREADY HIGH at X" if before else f"STOP {after[0]:.3f} ms after X" if after else "no stop"
    iso = f"film speed {100 * 2 ** ((int(cam[1], 16) - 24) / 4):.0f}, shutter code {cam[7]}, light {cam[8]}, byte5 {cam[4]}" if cam else "no message after"
    print(f"shot {n} at {x0/1e3:7.2f} s: {what:27} | reply {ans} | X low {x1-x0:.3f} ms | {iso} | green edges: " + (" ".join(f"{t[q]-x0:+.3f}{'up' if C[q] else 'dn'}" for q in e[:8]) or "none"))
