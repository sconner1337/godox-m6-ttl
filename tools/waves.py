"""Voltage recordings from the XIAO (green C on D0, yellow A on D1), 15 ms before X falls to 50 ms after.
  python waves.py FILE.wave      one line about one shot; exit code 0 quiet, 2 something moved, 3 invalid recording
  python waves.py --all NAME     every shot of session NAME: table + captures/NAME-waves.png (full) and NAME-waves-zoom.png (-1..+5 ms)
A file is the XIAO's line "wave xoff end load over [cpull apull] HEX": the raw 32 KB ring, even bytes = green, odd = yellow.
X time (0) is when the XIAO's interrupt saw X fall (a few tens of us late, so the search starts 1 ms before it). Recordings
made before 2026-12-21 16:10 were triggered at X *rising* (a bug): their 0 is 47.7 ms after the shutter opened.
Threshold: 6 x the noise (median absolute deviation) before X, at least 0.12 V on green and 0.5 V on yellow. Yellow floats
(the camera doesn't drive A), so X switching on and off couples ~0.3 V blips into it; those are ignored. A normal camera
message on green (a 90-200 us pulse followed by clock bits, up to ~8 ms) is reported as "camera message", not as a candidate."""
import sys, os, glob, numpy as np
CAP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "captures")
DT, V, RING = 2e-6, 3.3 / 255, 32768
LOAD = ["", "green driven up at X", "green driven down at X"]

def read(f):
    p = open(f).read().split()
    xoff, end, load, over = map(int, p[1:5]); pulls = p[5:7] if len(p) > 6 else ["?", "?"]
    xrise = int(p[7]) if len(p) > 8 else -1
    if xoff < 0:                                                      # the XIAO missed X falling: place it 47.682 ms before X rising
        xoff = (xrise - int(round(47.682e-3 / DT))) % RING
    raw = np.frombuffer(bytes.fromhex(p[-1]), np.uint8)
    if len(raw) != RING: raise ValueError(f"{len(raw)} bytes, expected {RING}")
    idx = (end + np.arange(RING)) % RING                             # oldest first
    t = (np.arange(RING) - (xoff - end) % RING) * DT * 1e3            # ms from X
    ch = idx % 2
    w = {k: (t[ch == c], raw[idx[ch == c]] * V) for c, k in ((0, "C"), (1, "A"))}
    return w, load, over, pulls

def events(t, v, base, thr, t0=-1.0, t1=49.0):
    """Runs where |v - base| > thr between t0 and t1 ms: (start ms, length us, min V, max V)"""
    m = (t >= t0) & (t < t1) & (np.abs(v - base) > thr); out = []
    k = np.flatnonzero(np.diff(np.concatenate(([0], m.astype(int), [0]))))
    for a, b in zip(k[::2], k[1::2]): out.append((t[a], (b - a) * 2 * DT * 1e6, v[a:b].min(), v[a:b].max()))
    return out

def summary(f):
    try: w, load, over, pulls = read(f)
    except Exception as e: return 3, f"INVALID ({e})"
    if over: return 3, "INVALID: the ADC lost samples, green/yellow order not trusted. Repeat the shot."
    hit = False; lines = []; msgs = []
    for k in "CA":
        t, v = w[k]; pre = v[(t > -14) & (t < -1.05)]; base = np.median(pre)
        thr = max(0.12 if k == "C" else 0.5, 6 * np.median(np.abs(pre - base)))
        loaded = k == "C" and load
        post = v[(t >= 0.2) & (t < 45)]; pm = np.median(post)
        ev = events(t, v, base, thr)
        if loaded: ev = [e for e in events(t, v, pm, thr, t0=0.15)]   # a drive at X makes its own step on green
        if k == "C": msgs = []
        if k == "C":                                                  # normal camera messages: a long pulse, then clock bits
            for e in [e for e in ev if 90 <= e[1] <= 200 and e[3] > 2.5]:
                if not any(m <= e[0] < m + 8 for m in msgs): msgs.append(e[0])
        ev = [e for e in ev if not any(m - 0.1 <= e[0] < m + 8 for m in msgs)]   # yellow picks up green's messages (ADC crosstalk)
        name = {"C": "green", "A": "yellow"}[k]
        s = f"{name} {base:.2f} V before, {pm:.2f} after (min {post.min():.2f}, max {post.max():.2f}, thr {thr:.2f})"
        if msgs and k == "C": s += ", camera message at " + ", ".join(f"{m:.1f}" for m in msgs) + " ms (normal)"
        if ev:
            hit = True; s += f", {len(ev)} change(s): " + "; ".join(f"{a:.3f} ms {b:.0f} us {c:.2f}-{d:.2f} V" for a, b, c, d in ev[:4])
        lines.append(s)
    tag = f"pulls green {pulls[0]} yellow {pulls[1]}" + (f", {LOAD[load]}" if load else "")
    return (2 if hit else 0), tag + " | " + " | ".join(lines)

def plot(name):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fs = sorted(glob.glob(os.path.join(CAP, name + "-shot*.wave")))
    if not fs: print("no wave files for", name); return
    for zoom in (False, True):
        fig, ax = plt.subplots(len(fs), 1, figsize=(12, 1.3 * len(fs) + 1), sharex=True, squeeze=False)
        for a, f in zip(ax[:, 0], fs):
            try: w, load, _, pulls = read(f)
            except Exception: continue
            for k, c in (("C", "#2e9e44"), ("A", "#d4a000")): a.plot(*w[k], color=c, lw=0.8, marker="." if zoom else None, ms=2)
            a.axvline(0, color="#d92d20", lw=0.8); a.set_ylim(-0.1, 3.4); a.set_yticks([0, 3.3])
            if zoom: a.set_xlim(-1, 5)
            a.text(1.005, 0.5, os.path.basename(f)[len(name) + 1:-5] + f"\nC {pulls[0]} A {pulls[1]}", transform=a.transAxes, va="center", fontsize=8)
        ax[-1, 0].set_xlabel("ms from X (red line, a little late). Green = C, yellow = A")
        fig.tight_layout(); out = os.path.join(CAP, name + ("-waves-zoom.png" if zoom else "-waves.png")); fig.savefig(out, dpi=110); plt.close(fig); print(out)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--all":
        for f in sorted(glob.glob(os.path.join(CAP, a[1] + "-shot*.wave"))): print(os.path.basename(f), summary(f)[1])
        plot(a[1])
    else:
        code, s = summary(a[0]); print({0: "quiet  ", 2: "SOMETHING MOVED  ", 3: ""}[code] + s); sys.exit(code)
