"""Record the hot-shoe signals and list every level change.
  python capture.py NAME [seconds=60] [MHz=4]      record to captures/NAME.npz and report
  python capture.py --read NAME                    report an earlier recording
Wires: D0/PB0 = X red, D1/PB1 = A yellow, D2/PB2 = B blue, D3/PB3 = C green.
Records raw first: writing compressed .sr files while recording stalls the PC and the analyser stops after ~4 s.
The .npz holds each change (sample number, new 4-bit state), which loses nothing."""
import sys, os, shutil, subprocess, tempfile, numpy as np
CLI = os.environ.get("SIGROK_CLI") or shutil.which("sigrok-cli") or r"C:\Program Files\sigrok\sigrok-cli\sigrok-cli.exe"
CAP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "captures")
NAMES = ["X red", "A yellow", "B blue", "C green"]

def record(name, seconds, mhz):
    out = os.path.join(CAP, name + ".npz")
    if os.path.exists(out): sys.exit(out + " already exists, choose another name")
    raw = os.path.join(tempfile.gettempdir(), "hotshoe_%d.bin" % os.getpid())
    want = int(seconds * mhz * 1e6)
    r = subprocess.run([CLI, "--driver", "fx2lafw", "--config", f"samplerate={mhz}m", "--samples", str(want),
                        "--channels", "D0,D1,D2,D3", "-O", "binary", "--output-file", raw], capture_output=True, text=True)
    if not os.path.exists(raw): sys.exit("recording failed: " + r.stderr)
    d = np.memmap(raw, np.uint8, "r"); n = len(d); at, st = [0], [d[0] & 15]; prev = d[0] & 15
    for s in range(0, n, 1 << 24):
        v = d[s:s + (1 << 24)] & 15; p = np.concatenate(([prev], v[:-1])); i = np.flatnonzero(v != p)
        at += (i + s).tolist(); st += v[i].tolist(); prev = v[-1]
    np.savez_compressed(out, at=np.array(at, np.int64), state=np.array(st, np.uint8), n=n, rate=mhz * 1e6)
    del d; os.remove(raw)
    print(f"saved {out}" + ("" if n >= want else f"  INCOMPLETE: {n} of {want} samples. {r.stderr.strip()}"))
    return n >= want

def report(name, limit=60):
    z = np.load(os.path.join(CAP, name + ".npz")); at, st, n, rate = z["at"], z["state"], int(z["n"]), float(z["rate"])
    print(f"{n/rate:.3f} s at {rate/1e6:g} MHz")
    for b, nm in enumerate(NAMES):
        v = (st >> b) & 1; k = np.flatnonzero(np.diff(v)) + 1; t = at[k]; ends = np.append(t[1:], n)
        high = sum((np.append(at[1:], n) - at)[v == 1]) / n * 100
        print(f"{nm}: starts {v[0]}, high {high:.2f}%, {len(k)} changes")
        for j in range(min(limit, len(k))): print(f"   {t[j]/rate*1e3:12.4f} ms -> {v[k[j]]} for {(ends[j]-t[j])/rate*1e6:.2f} us")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--read": report(a[1])
    else:
        ok = record(a[0], float(a[1]) if len(a) > 1 else 60, int(a[2]) if len(a) > 2 else 4); report(a[0]); sys.exit(0 if ok else 1)
