"""Wake-up timing: python wake_timing.py captures/NAME.npz [...]
After each wake pulse (C high > 3 ms) the camera reads the flash first (Q0), then sends its 10 bytes (W0), then reads again (Q1).
For each wake this prints: wake pulse length, wake end -> Q0, Q0 -> W0 and W0 -> Q1 (header rising edges, us), the reply the
flash gave in Q0 and Q1, and the camera's W0 message. Q0->W0 changes with the reply (23 us shorter when
reply byte 2 bit 40 is clear): a no-film way to see which reply bits the camera acts on."""
import sys, numpy as np

def frames(npz):
    z = np.load(npz); at, st, rate = z["at"], z["state"], float(z["rate"])
    us = lambda i: at[i] / rate * 1e6
    c = (st >> 3) & 1; b = (st >> 2) & 1
    kc = np.flatnonzero(np.diff(c.astype(np.int8))) + 1
    rises = [i for i in kc if c[i]]; falls = {i: None for i in kc if not c[i]}
    kf = np.array([i for i in kc if not c[i]])
    out = []                                                  # (start us, length us, kind, bytes)
    for r in rises:
        j = np.searchsorted(kf, r)
        if j >= len(kf): break
        f = kf[j]; ln = us(f) - us(r)
        kind = "wake" if ln > 3000 else "read" if 70 < ln < 130 else "write" if 130 <= ln < 250 else None
        if kind: out.append([us(r), ln, kind, [], us(f)])
        elif ln < 70 and out and out[-1][2] in ("read", "write"):      # a data clock: sample B just before its falling edge
            v = int(st[np.searchsorted(at, at[f] - 1, "right") - 1] >> 2 & 1); out[-1][3].append(v)
    for o in out:
        bits = o[3]; o[3] = " ".join(f"{sum(bits[k*8+i] << i for i in range(8)):02X}" for k in range(len(bits) // 8))
    return out

for npz in (sys.argv[1:] if __name__ == "__main__" else []):
    fr = frames(npz)
    print(f"== {npz}")
    print(" wake ms   len_us  wake->Q0  Q0->W0     W0->Q1     Q0 reply             W0 camera                       Q1 reply")
    for i, f in enumerate(fr):
        if f[2] != "wake": continue
        nx = fr[i + 1:i + 4]
        if len(nx) < 3 or [x[2] for x in nx] != ["read", "write", "read"]: print(f" {f[0]/1000:9.1f}  (no Q0/W0/Q1 after it: {[x[2] for x in nx]})"); continue
        q0, w0, q1 = nx
        print(f" {f[0]/1000:9.1f} {f[1]:7.0f} {q0[0]-f[4]:9.1f} {w0[0]-q0[0]:9.1f} {q1[0]-w0[0]:10.1f}   {q0[3]:20} {w0[3]:31} {q1[3]}")
