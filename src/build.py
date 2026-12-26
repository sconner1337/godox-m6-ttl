#!/usr/bin/env python3
"""Build the patch from source and compare it with the published build.

    python src/build.py L            Godox iT30Pro L (Leica)  V1.01
    python src/build.py N            Godox iT30Pro N (Nikon)  V1.02
    python src/build.py L N --write  also rewrite firmware/patches/*.json and docs/installer/patches.js

Needs: Python 3, Pillow, and the GNU Arm toolchain (arm-none-eabi-gcc, as, ld, objcopy, nm, size) on PATH;
or set ARM_PREFIX, for example ARM_PREFIX=/opt/arm/bin/arm-none-eabi-
Needs Godox's own firmware in firmware/stock/ (see firmware/README.md). It is not in this repository.
The finished image goes to out/. The published build was made with Arm GNU Toolchain 14.2.Rel1 and Pillow's
FreeType; another version may give other bytes. tools/patch.py always gives the published build.

How the image is laid out, and what every changed place does: docs/firmware-internals.md
"""
import base64, hashlib, json, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(HERE, "shared"), os.path.join(HERE, "nikon"), os.path.join(ROOT, "tools")]
import fwtool, mkttf
from nikon_map import to

ARM = os.environ.get("ARM_PREFIX", "arm-none-eabi-")
AUX_FILE, AUX_RUN, MAIN_RUN = 0xA0000, 0x08002000, 0x0800C000   # where the two programs sit in the file, and where they run
AUX_CODE, MAIN_CODE = 0x08006D00, 0x080AB800                     # our code, in erased flash of each chip
FONT_AT, FREE_END = 0x0809B540, 0x080AC000                       # our fonts and screen code: FONT_AT .. MAIN_CODE
GUIDE, GUIDE_WIDE = 105, 74                                     # guide numbers for the distances on the screen, in tenths (metres, ISO 100): bare head, wide panel. Measured by others: docs/measurements.md, 8
HOOKS = ("c_cycle", "c_screen", "c_load", "c_pack", "c_button", "c_defaults", "c_touch", "c_wheel")
H = bytes.fromhex

MODELS = {
    "L": dict(name="iT30ProL_V1.01", system="Leica", version="V1.01", status="tested on a real flash", zip="Godox_iT30proL_V1.01.zip",
              payload="5416349f9c021cfd34833ce89ef22ef5", built="e7dc4fcb6d730fc43aa6017fea7dd5f8"),
    "N": dict(name="iT30ProN_V1.02", system="Nikon", version="V1.02", status="UNTESTED: emulator only", zip="Godox_Firmware_iT30ProN_V1.02.zip",
              payload="49cc7b6b45efb861ce917281617c7944", built="3e3230395792ba8c5b6fc22d6a74d324"),
}

md5 = lambda b: hashlib.md5(b).hexdigest()
def run(tool, *a): return subprocess.run([ARM + tool, *a], check=True, capture_output=True, text=True).stdout

def bl(at, target):
    """The machine code of a Thumb BL (call) at `at` to `target`."""
    off = target - (at + 4); assert -(1 << 24) <= off < (1 << 24) and not off & 1
    s = (off >> 24) & 1; i1, i2 = (off >> 23) & 1, (off >> 22) & 1
    return struct.pack("<HH", 0xF000 | s << 10 | (off >> 12) & 0x3FF, 0xD000 | (1 - (i1 ^ s)) << 13 | (1 - (i2 ^ s)) << 11 | (off >> 1) & 0x7FF)

def bw(at, target):
    """The same jump without a return address (B.W)."""
    b = bytearray(bl(at, target)); b[3] &= 0xBF; return bytes(b)

def link(obj, org, d, extra=()):
    e, b = os.path.join(d, f"{org:x}.elf"), os.path.join(d, f"{org:x}.bin")
    run("ld", "-Ttext", hex(org), "-e", "0", "--no-warn-rwx-segments", *extra, obj, "-o", e)
    for l in run("size", "-A", e).splitlines():
        assert not (l.split()[:1] in (['.data'], ['.bss']) and int(l.split()[1])), "the patch must not need RAM set up"
    run("objcopy", "-O", "binary", e, b)
    sym = {l.split()[2]: int(l.split()[0], 16) & ~1 for l in run("nm", e).splitlines() if len(l.split()) == 3}
    return open(b, "rb").read(), sym

def source(name, letter):
    """A shared source; for the Nikon version every flash and RAM address is translated. An address that is not in the map stops the build."""
    t = open(os.path.join(HERE, "shared", name), encoding="utf8").read()
    if letter == "L": return t
    t = re.sub(r"0x(?:20|08)[0-9A-Fa-f]{6}(?![0-9A-Fa-f])", lambda m: "0x%08X" % to(int(m[0], 16)), t)
    if name == "main.s": return t + open(os.path.join(HERE, "nikon", "main_n.s"), encoding="utf8").read()
    for old, new in (   # Nikon version only: a finger that went down in the panel stays Godox's until it is lifted, also when MENU shuts the panel meanwhile
            ("{ own->held = data[0x0E] != 0; data[0x0E] = 0; }", "{ if (own->held == 2 && data[0x0E]) return; own->held = data[0x0E] != 0; data[0x0E] = 0; }"),
            ("if (!data[0x0E]) own->held = 0; data[0x0E] = 0; }", "if (!data[0x0E]) own->held = 0; data[0x0E] = 0; }\n    else own->held = data[0x0E] ? 2 : 0;")):
        assert t.count(old) == 1, old; t = t.replace(old, new)
    return t

def aux_leica(a):       # hot-shoe chip, Leica version: (chip, address, stock bytes, new bytes, why)
    call = lambda at, old, new, why: ("aux", at, bl(at, old), bl(at, a[new]), why)
    return [
        ("aux", 0x08002754, H("082b"), H("0e2b"), "pulse decoder: 'answer' = counts 14-27 (stock 14-21; the M6 TTL gives 22)"),
        ("aux", 0x08002738, H("ff29"), H("3029"), "pulse decoder: give up after 48 counts"),
        ("aux", 0x080027C0, H("1738"), H("1c38"), "pulse decoder: 'camera sends' from count 28"),
        ("aux", 0x080027C2, H("1328"), H("0e28"), "pulse decoder: 'camera sends' = counts 28-42"),
        ("aux", 0x080027A2, H("5a210470"), bl(0x080027A2, a["first"]), "first reply byte from the reply buffer, not always 5A"),
        ("aux", 0x080029D6, H("0078e406"), bl(0x080029D6, a["path"]), "M6 TTL: the plain 'X fires the flash' path"),
        ("aux", 0x08002A6C, H("154803f04ffa"), bl(0x08002A6C, a["stop"]) + H("c046"), "watch CLOCK for the stop during the burst"),
        ("aux", 0x08005E1C, H("214b0022"), bl(0x08005E1C, a["b0"]), "status for the main chip: film flag, film speed"),
        call(0x08004F52, 0x080055F8, "boot", "after a restart always send the true status once"),
        call(0x0800514E, 0x080055F8, "mark", "never swallow a change of the film flag"),
        call(0x0800519E, 0x080055F8, "mark", "the same, no digital camera"),
        ("aux", 0x08005FB8, H("28785a26"), bl(0x08005FB8, a["reply"]), "the reply: 30 60/40 comp 14 00 00 for the M6 TTL"),
        ("aux", 0x08005FBC, H("154d"), H("70bd"), "leave the reply builder"),
    ]

def aux_nikon(a):       # hot-shoe chip, Nikon version
    call = lambda at, old, new, why: ("aux", at, bl(at, old), bl(at, a[new]), why)
    return [
        call(0x080063EC, 0x08002CB8, "init", "our memory cleared before anything runs"),
        call(0x08005642, 0x08004590, "tick", "every 200 us: stock, or the film pins while M6 or CLE is picked"),
        ("aux", 0x0800283E, H("28780028"), bl(0x0800283E, a["data"]), "the clock contact has gone high: the M6 talks"),
        call(0x08002824, 0x08006000, "stop", "watch the clock contact for the stop during the burst"),
        ("aux", 0x08005B42, H("1b4b0021"), bl(0x08005B42, a["b0"]), "film flag and film speed for the main chip"),
        call(0x08004CD2, 0x08005810, "boot", "after a restart always send the true status once"),
        call(0x0800499E, 0x08004874, "doze", "asleep: the M6's clock wakes the flash too"),
        call(0x0800645A, 0x08004F90, "link", "no talk with the main chip while the M6 is about to speak"),
    ]

def main_chip(m, t):    # main chip, both versions; t() gives the address in the version being built
    call = lambda at, old, new, why: ("main", t(at), bl(t(at), t(old)), bl(t(at), m[new]), why)
    return [
        ("main", t(0x0800F7DA), H("21f00801"), bl(t(0x0800F7DA), m["prep"]), "r4 = 0 = nothing burnt"),
        call(0x0800F7F8, 0x080279FC, "early", "camera has already said stop: the tube stays dark"),
        call(0x0800F804, 0x08027874, "burst", "film burst until the stop"),
        ("main", t(0x0800F808), H("4ff40030a061"), H("044600bf00bf"), "the tube is already off; keep the burst length"),
        ("main", t(0x0800F81A), H("6420") + bl(t(0x0800F81C), t(0x080279FC)), H("2046") + bl(t(0x0800F81C), m["heat"]), "count the heat"),
        call(0x0802D6DC, 0x0801093C, "tick", "count the lock after a film burst down"),
        ("main", t(0x0800DAD8), H("10b52148"), bw(t(0x0800DAD8), m["gate"]), "no 'ready' while locked"),
        ("main", t(0x0800EFD8), H("00f0f800"), bl(t(0x0800EFD8), m["cycle"]), "mode button: TTL > M6 > CLE > M > Multi"),
        call(0x0802C054, 0x0803B3AC, "button", "the name on the mode button"),
        ("main", t(0x08044A0A), H("18bf"), H("00bf"), "run the screen hook in Multi too"),
        call(0x08044A0C, 0x0800E8B8, "screen", "our screens"),
        call(0x080190DC, 0x080310E4, "load", "settings: load ours"),
        call(0x0801912E, 0x0800E70C, "defaults", "no saved settings: ours too"),
        call(0x0800C8C6, 0x0800E70C, "defaults", "factory reset: ours too"),
        call(0x0801D4CA, 0x0800DDEC, "pack", "settings: save ours"),
        call(0x08016BC4, 0x0800DDEC, "pack", "settings: compare with ours"),
        ("main", t(0x08040B80), (t(0x0804F848) | 1).to_bytes(4, "little"), (m["touch"] | 1).to_bytes(4, "little"), "the finger: ours after stock"),
        call(0x0800DD2A, 0x08014A84, "up", "the wheel, one way"),
        call(0x0800DD34, 0x0800E0AC, "down", "the wheel, the other"),
    ]

def stock_file(letter):
    p = os.path.join(ROOT, "firmware", "stock", MODELS[letter]["name"] + ".bin")
    if not os.path.exists(p): sys.exit(f"missing: {p}\nGet Godox's own file first: firmware/README.md")
    return p

def build(letter, say=print):
    """-> (stock file, finished file, list of changes, symbols of the hot-shoe chip, symbols of the main chip)"""
    M = MODELS[letter]; raw = open(stock_file(letter), "rb").read(); image, _, name = fwtool.parse(raw)
    if md5(image) != M["payload"]: sys.exit(f"{stock_file(letter)} is not Godox's {M['name']}")
    if letter == "N": mkttf.STOCK_FNS = struct.unpack_from("<II", image, 0x08054784 - MAIN_RUN)     # the two routines every stock font points to
    fonts, header = mkttf.make(FONT_AT); c_at = FONT_AT + len(fonts) + 15 & ~15
    with tempfile.TemporaryDirectory() as d:
        o = lambda n: os.path.join(d, n); w = lambda n, t: open(o(n), "w", encoding="utf8").write(t)
        w("look_fonts.h", header); w("model.h", open(os.path.join(HERE, "models", M["name"] + ".h"), encoding="utf8").read())
        w("main.s", source("main.s", letter)); w("look.c", source("look.c", letter))
        w("c.ld", "SECTIONS { .text : { *(.text .text.*) *(.rodata .rodata.*) } .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) } /DISCARD/ : { *(.comment) *(.note*) *(.ARM.*) } }")
        run("as", os.path.join(HERE, *(("leica", "shoe.s") if letter == "L" else ("nikon", "shoe_n.s"))), "-o", o("shoe.o")); run("as", o("main.s"), "-o", o("main.o"))
        run("gcc", "-mcpu=cortex-m4", "-mthumb", "-mfloat-abi=soft", "-Os", "-ffreestanding", "-fno-builtin", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-jump-tables",
            "-fno-tree-loop-distribute-patterns", "-Wall", "-Wextra", "-Werror", f"-DGUIDE={GUIDE}", f"-DGUIDE_WIDE={GUIDE_WIDE}", "-I", d, "-c", o("look.c"), "-o", o("look.o"))
        ax, a = link(o("shoe.o"), AUX_CODE, d); cc, c = link(o("look.o"), c_at, d, ("-T", o("c.ld")))
        mn, m = link(o("main.o"), MAIN_CODE, d, [f"--defsym={k}=0x{c[k] | 1:x}" for k in HOOKS])
    assert c_at + len(cc) <= MAIN_CODE and MAIN_CODE + len(mn) <= FREE_END and AUX_CODE + len(ax) <= AUX_RUN + 0x8000, "too big"
    P = (aux_leica(a) if letter == "L" else aux_nikon(a)) + [("aux", AUX_CODE, b"\xff" * len(ax), ax, "new code, hot-shoe chip")]
    if letter == "N": P.append(("main", 0x0801C2DA, H("8df806908df80790"), bl(0x0801C2DA, m["pick"]) + H("aff30080"), "tell the hot-shoe chip which mode is picked, and the compensation"))
    P += main_chip(m, to if letter == "N" else lambda x: x)
    P += [("main", FONT_AT, b"\xff" * len(fonts), fonts, "fonts (Blinker, OFL)"), ("main", c_at, b"\xff" * len(cc), cc, "screen code"), ("main", MAIN_CODE, b"\xff" * len(mn), mn, "new code, main chip")]
    img = bytearray(image); changes = []
    for chip, at, old, new, why in P:
        off = AUX_FILE + at - AUX_RUN if chip == "aux" else at - MAIN_RUN
        assert img[off:off + len(old)] == old and len(old) == len(new), f"{chip} {at:08X}: expected {old[:8].hex()}, found {img[off:off + 8].hex()}"
        img[off:off + len(new)] = new; changes.append((chip, at, off, new, why)); say(f"  {chip:4} {at:08X} {len(new):5} bytes  {why}")
    return raw, fwtool.pack(bytes(img), name), changes, a, {**m, **c}

def main():
    letters = [x for x in sys.argv[1:] if x in MODELS]
    if not letters: sys.exit(__doc__)
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    for letter in letters:
        M = MODELS[letter]; print(f"iT30Pro {letter} ({M['system']}), {M['status']}")
        raw, done, changes, _, _ = build(letter); payload = done[:0xA8000]; same = md5(payload) == M["built"]
        path = os.path.join(ROOT, "out", M["name"] + "_film-ttl.bin"); open(path, "wb").write(done)
        print(f"  wrote {path}\n  image MD5 {md5(payload)}: " + ("the published build, byte for byte" if same else f"NOT the published build ({M['built']})"))
        if "--write" in sys.argv:
            assert same, "only the published build may be written"
            patch = dict(model="iT30Pro" + letter, letter=letter, system=M["system"], name=M["name"], version=M["version"], status=M["status"], zip=M["zip"], stock_md5=md5(raw), patched_md5=md5(done),
                         writes=[dict(chip=c, address="0x%08X" % at, offset=off, why=why, data=base64.b64encode(new).decode()) for c, at, off, new, why in changes])
            open(os.path.join(ROOT, "firmware", "patches", M["name"] + "_film-ttl.json"), "w", newline="\n").write(json.dumps(patch, indent=1) + "\n")
    if "--write" in sys.argv:
        all_ = {}
        for f in sorted(os.listdir(os.path.join(ROOT, "firmware", "patches"))):
            if f.endswith(".json"): p = json.load(open(os.path.join(ROOT, "firmware", "patches", f))); p["writes"] = [[w["offset"], w["data"]] for w in p["writes"]]; all_[p["letter"]] = p
        open(os.path.join(ROOT, "docs", "installer", "patches.js"), "w", newline="\n").write("// Made by src/build.py --write from firmware/patches. Do not edit.\n'use strict';\nconst PATCHES = " + json.dumps(all_, indent=1) + ";\n")

if __name__ == "__main__": main()
