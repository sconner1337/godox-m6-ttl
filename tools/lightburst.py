"""One burst seen by the red LED (light trigger, time 0 = start of the light). lightburst.py FILE.wave ... : how long, cut or faded, a second burst?"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import waves
def one(f):
    w, _, over, _ = waves.read(f); t, l = w["A"]; pre = l[(t > -12) & (t < -.3)]; b = np.median(pre) if len(pre) else l.min(); s = np.convolve(l - b, np.ones(3) / 3, "same"); m = (t > -.3) & (t < 38); top = s[m].max()
    if over: return "SAMPLES LOST"
    if top < .03: return f"almost no light, peak {top:.3f} V, lit 0 ms"
    on = np.flatnonzero(m & (s > .1 * top)); half = np.flatnonzero(m & (s > .5 * top)); g = np.flatnonzero(np.diff(t[on]) > .3); end = on[g[0]] if len(g) else on[-1]; lit = t[end] - t[on[0]]
    k = max(1, int(round(.02 / (t[1] - t[0])))); i = np.arange(on[0], min(end + 2, len(s) - k)); drop = max((s[j] - s[j + k]) / max(s[j], .05 * top) for j in i if s[j] > .15 * top)      # share of the light lost within 20 us
    return f"lit {lit:.3f} ms, over half {t[half[-1]] - t[half[0]]:.3f} ms, peak {top:.2f} V{' (LED at its limit)' if top > 1.9 else ''}, " + ("CUT" if drop > .5 else "faded by itself") + (f", SECOND BURST {t[on[g[0] + 1]]:.1f} ms later" if len(g) and s[on[g[0] + 1]:].max() > .15 * top else "")
if __name__ == "__main__": [print(one(f)) for f in sys.argv[1:]]
