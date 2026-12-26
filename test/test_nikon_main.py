"""The Leica version's own tests, with every address moved to the Nikon firmware by src/nikon/nikon_map.py. test_nikon_main.py look|fire [PART ...]
look: the whole main chip with screen, wheel, buttons and finger (test_look.py). fire: burst, stop, heat, lock (main-chip parts of test_firing.py). No hardware."""
import os, sys, re, io, contextlib, subprocess, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "src", "nikon")]
from nikon_map import to
MORE = {0x0800C8C4: 0x0800C838, 0x0800B800: 0x0800B800, 0x0800CF90: 0x0800CEE0, 0x0800DB08: 0x0800D8CC, 0x0800DC5C: 0x0800DA20, 0x0800E044: 0x0800DE10, 0x080102E0: 0x080100A8, 0x080107E6: 0x080104FA, 0x08010B1C: 0x08010860,
        0x08010B4C: 0x08010890, 0x08010B5C: 0x080108A0, 0x08010B90: 0x080108D4, 0x08010C60: 0x080109A4, 0x08011434: 0x08011178, 0x080115B0: 0x080112F4, 0x080143C0: 0x0801412C, 0x08014498: 0x08014204, 0x080158F4: 0x08015674,
        0x08015FFC: 0x080158C8, 0x0802D6B0: 0x0802D2D4, 0x0802D6BC: 0x0802D2E0, 0x0803C740: 0x0803C348, 0x0803C770: 0x0803C378, 0x0804EE60: 0x0804E8A8, 0x080106F8: 0x08010450, 0x080105F4: 0x08010354,
        0x20000078: 0x20000078, 0x20000424: 0x200003E0, 0x2000050E: 0x200004C6, 0x2000055B: 0x20000526, 0x2000055C: 0x20000512, 0x20000577: 0x2000052D, 0x20000590: 0x20000546, 0x200005CE: 0x20000584, 0x200005D9: 0x2000058F,
        0x200005F0: 0x200005A6, 0x20000602: 0x200005B8, 0x20000605: 0x200005BB, 0x20000608: 0x200005BE, 0x20000640: 0x200005FC, 0x2000071C: 0x200006D8, 0x20000ED8: 0x20000E94, 0x200012D4: 0x20001290, 0x200012EC: 0x200012A8,
        0x200012F0: 0x200012AC, 0x200012F4: 0x200012B0, 0x200012F8: 0x200012B4}
SAME = {0x08000000, 0x08001000, 0x08001001, 0x20000000, 0x2001E000, 0x2001F000, 0x2001FFFF}
LEFT = set()
def move(m):
    a = int(m[1], 16)
    if a in SAME: return m[0]
    for x, bit in ((a, 0), (a & ~1, a & 1)):
        if x in MORE: return "0x%08X" % (MORE[x] + bit)
    try: return "0x%08X" % to(a)
    except KeyError: LEFT.add(a); return m[0]
def moved(name): return re.sub(r"0x((?:20|08)[0-9A-Fa-f]{6})(?![0-9A-Fa-f])", move, open(os.path.join(HERE, name), encoding="utf8").read())
def look_source():
    emu = moved("flash_emu.py").replace("from patched import L as bl", "from patched import N as bl").replace("iT30ProL_V1.01", "iT30ProN_V1.02").replace("english-L.page", "english-N.page"); emu = emu.replace("os.path.abspath(__file__)", repr(os.path.join(HERE, "flash_emu.py")))
    for old, new in (("down=bool(left) or st['hold']; ", "down=bool(left) or st['hold']; st['up']=st.get('up',0)+(not down); "),      # keep the simulated finger until the firmware has really read it as lifted, twice
                     ("s.run(400); s.u.hook_del(k)", "s.run(5000,lambda:st.get('up',0)>=2); s.run(60); s.u.hook_del(k)")): assert emu.count(old) == 1, old; emu = emu.replace(old, new)
    t = moved("test_look.py").replace("os.path.abspath(__file__)", repr(os.path.join(HERE, "test_look.py"))); old = "b.wheel(2); g=until(b,lambda:b.t(14)==godox(b))"; assert t.count(old) == 1; t = t.replace(old, "b.wheel(2); b.run(600); g=until(b,lambda:b.t(14)==godox(b))")   # two clicks are two steps: look after the second
    assert not LEFT, sorted(map(hex, LEFT)); return emu, t
def emu():
    m = types.ModuleType("flash_emu"); exec(compile(look_source()[0], "flash_emu (Nikon)", "exec"), m.__dict__); sys.modules["flash_emu"] = m; return m
def main():
    kind, parts = sys.argv[1], sys.argv[2:]
    if kind == "look":
        L = re.search(r"^PARTS=(.*)$", look_source()[1], re.M)[1]; every = eval(L)
    else: every = ["burst", "limit", "edge", "heat", "gpt"]
    if len(parts) == 1 and os.environ.get("NIKON_ONE"):
        if kind == "look": emu(); t = look_source()[1]; sys.argv = ["test_look.py", parts[0]]; exec(compile(t, "test_look (Nikon)", "exec"), {"__name__": "__main__", "__file__": ""})
        else:
            t = moved("test_firing.py").replace("from patched import L as bt", "from patched import N as bt").replace("os.path.abspath(__file__)", repr(os.path.join(HERE, "test_firing.py")))
            assert not [x for x in LEFT if 0x0800C000 <= x < 0x20000000], sorted(map(hex, LEFT))
            last = "    on, off, m, h = both(NEW, 75);"; assert t.count(last) == 1; t = t[:t.index(last)] + 'if __name__ == "__main__": sys.exit(bad > 0)\n'      # uses the Leica version's hot-shoe code; test_shoe.py both has it for Nikon
            os.environ["M6MODE"] = hex(0x364D5F4E); sys.argv = ["test_firing.py", parts[0]]; exec(compile(t, "test_firing (Nikon)", "exec"), {"__name__": "__main__", "__file__": ""})
        return
    from concurrent.futures import ThreadPoolExecutor
    def one(x):
        t = time.time(); r = subprocess.run([sys.executable, "-B", os.path.abspath(__file__), kind, x], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, NIKON_ONE="1", PYTHONIOENCODING="utf-8")); return x, r.returncode, r.stdout + r.stderr[-1200:], time.time() - t
    with ThreadPoolExecutor(12) as ex: rs = list(ex.map(one, parts or every))
    for x, c, o, t in rs: print(f"[{x}, {t:.0f} s]\n{o}", end="")
    bad = [x for x, c, o, _ in rs if c or "***" in o or "FAIL" in o or "Error" in o]; good = sum(o.count("  ok  ") + o.count("PASS  ") for _, _, o, _ in rs); print(f"{kind}: {good} ok, " + ("ALL PASS" if not bad else f"FAILED: {bad}")); sys.exit(bool(bad))
if __name__ == "__main__": main()
