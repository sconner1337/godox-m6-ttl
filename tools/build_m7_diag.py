#!/usr/bin/env python3
"""Build a safe, READ-ONLY Leica M7 diagnostic firmware for the Godox iT30Pro L (V1.01).

    python tools/build_m7_diag.py

Output: out/iT30ProL_V1.01_m7-diag.bin

Safety:
  - ZERO changes to firing, quench, charging, overheat, or reply-payload logic on either chip.
  - When in TTL mode (the only mode where the M7 DIAG card is shown), firing behaves 100%
    identically to stock Godox V1.01 (safe 26 us TTL pop). Switching to M or Multi hides the
    diagnostic overlay so stock power settings are always visible.
  - Touch is blocked on the diagnostic screen (same hook as src/shared/look.c) so taps or
    forehead contact cannot silently change hidden settings or open the panel; MENU still works.
  - Hot-shoe chip widens the header pulse windows (14-27 / 28-42, timeout 80 counts),
    records CLOCK pulse widths + SPI RX length inside the ISRs, and copies the 10 raw camera
    bytes + 5 pulse/RX stats into the unused tail (bytes 0x09..0x17) of the status packet.
"""
import hashlib, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ROOT, "src"), HERE]
import fwtool

ARM = os.environ.get("ARM_PREFIX", "arm-none-eabi-")
AUX_FILE, AUX_RUN, MAIN_RUN = 0xA0000, 0x08002000, 0x0800C000
AUX_CODE, MAIN_CODE = 0x08006D00, 0x0809B540
STOCK_PAYLOAD_MD5 = "5416349f9c021cfd34833ce89ef22ef5"
H = bytes.fromhex

AUX_ASM = r"""
.syntax unified
.cpu cortex-m0
.thumb
.equ DIAG,    0x20000A60        @ 8 bytes above aux stack (0x20000A58): [0]=P_SHORT [1]=P_LONG [2]=P_CNT [3]=P_LAST [4]=RX_MAX
.equ CAMBUF,  0x20000304        @ 10 bytes from camera
.equ STATUS,  0x200002D4        @ 24-byte status buffer for main chip
.equ LAST,    0x200002EC        @ last status packet acknowledged by main chip

.global log_pulse, log_rx, b0_diag, boot_diag, mark_diag

.thumb_func
log_pulse:                      @ at 0x08002748: replaces ldrb r0,[r5,#0]; movs r1,#0x80. r5 = 0x20000275 (pulse count)
    push {r2, r3, lr}
    ldrb r0, [r5, #0]
    cmp r0, #6                  @ ignore short bit-clock pulses (~4 counts = 18 us)
    blo 3f
    ldr r2, =DIAG
    ldrb r3, [r2, #2]           @ P_CNT++
    adds r3, r3, #1
    strb r3, [r2, #2]
    strb r0, [r2, #3]           @ P_LAST = count (capped at 80)
    cmp r0, #28
    bhs 1f
    strb r0, [r2, #0]           @ P_SHORT (6..27)
    b 3f
1:  cmp r0, #80
    bhs 3f
    strb r0, [r2, #1]           @ P_LONG (28..79)
3:  movs r1, #0x80
    pop {r2, r3, pc}

.thumb_func
log_rx:                         @ at 0x080045D0 (SPI RX ISR): replaces uxtb r0,r0; strb r0,[r7,#0]. r0 = new RXCNT, r7 = 0x20000277. Preserves r0,r1,r4..r7
    push {r2, r3, lr}
    uxtb r0, r0
    strb r0, [r7, #0]
    ldr r2, =DIAG
    ldrb r3, [r2, #4]           @ RX_MAX = max(RX_MAX, r0)
    cmp r0, r3
    bls 1f
    strb r0, [r2, #4]
1:  pop {r2, r3, pc}

.thumb_func
b0_diag:                        @ at 0x08005E1C: replaces ldr r3,=0x200002EC; movs r2,#0. r1 = STATUS. Free: r0, r2, r3, r5, r6
    push {r0, lr}
    ldr r3, =CAMBUF             @ copy 10 camera bytes -> status[0x09..0x12]
    movs r5, #0
2:  ldrb r0, [r3, r5]
    movs r6, r5
    adds r6, #9
    strb r0, [r1, r6]
    adds r5, r5, #1
    cmp r5, #10
    blo 2b
    ldr r2, =DIAG               @ copy 5 diag bytes -> status[0x13..0x17]
    movs r5, #0
3:  ldrb r0, [r2, r5]
    movs r6, r5
    adds r6, #19
    strb r0, [r1, r6]
    adds r5, r5, #1
    cmp r5, #5
    blo 3b
    pop {r0}
    ldr r3, =LAST
    movs r2, #0
    pop {pc}

.thumb_func
boot_diag:                      @ at 0x08004F52: zero DIAG, run stock copy, then force LAST[0x15]=0x55 (!= 0) so initial clean diag status always goes out
    push {r4, lr}
    ldr r0, =DIAG
    movs r1, #0
    str r1, [r0, #0]
    str r1, [r0, #4]
    ldr r3, =0x080055F9
    blx r3
    ldr r0, =LAST
    movs r1, #0x55
    strb r1, [r0, #0x15]
    pop {r4, pc}

.thumb_func
mark_diag:                      @ at 0x0800514E and 0x0800519E: replaces 0x080055F8 (24-byte copy). Copy only stock bytes [0..8] so LAST[0x09..0x17] only updates on a real ACKed send
    ldr r2, =STATUS
    ldr r1, =LAST
    movs r0, #0
1:  ldrb r3, [r2, r0]
    strb r3, [r1, r0]
    adds r0, r0, #1
    cmp r0, #9
    blo 1b
    bx lr
.ltorg
"""

MAIN_ASM = r"""
.syntax unified
.cpu cortex-m4
.thumb
.global diag_screen, diag_touch

.thumb_func
diag_screen:                    @ at 0x08044A0C: run stock band drawer (except Multi), then our diag overlay
    push {r4, lr}
    ldr r1, =0x20000584
    ldrb r1, [r1]
    and r1, r1, #3
    cmp r1, #2
    beq 1f
    ldr r1, =0x0800E8B9
    blx r1
1:  mov r4, r0
    ldr r1, =c_diag_screen
    blx r1
    mov r0, r4
    pop {r4, pc}

.thumb_func
diag_touch:                     @ in place of LVGL's touch read pointer at 0x08040B80: r0 = driver, r1 = data
    push {r4, lr}
    mov r4, r1
    ldr r2, =0x0804F849
    blx r2
    mov r0, r4
    ldr r1, =c_diag_touch
    blx r1
    pop {r4, pc}
.ltorg
"""

MAIN_C = r"""
#include "model.h"
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef struct obj obj;

#define RAM8(a)   (*(volatile u8 *)(a))
#define OBJ(a)    (*(obj *volatile *)(a))
#define FW(a, ret, ...) ((ret (*)(__VA_ARGS__))((a) | 1u))
#define USER(o)   (*(obj **)((u8 *)(o) + 0x10))
#define PARENT(o) (*(obj **)((u8 *)(o) + 4))
#define XY(o, i)  (((volatile short *)((u8 *)(o) + 0x14))[i])
#define FLAGS(o)  (*(u32 *)((u8 *)(o) + 0x1C))

#define prop(o, id, v) FW(LV_OBJ_SET_LOCAL_STYLE_PROP, void, obj *, int, u32, u32)(o, id, v, 0)
#define set_text       FW(LV_LABEL_SET_TEXT, void, obj *, const char *)
#define align          FW(LV_OBJ_ALIGN, void, obj *, int, int, int)
#define set_size       FW(LV_OBJ_SET_SIZE, void, obj *, int, int)
#define add_flag       FW(LV_OBJ_ADD_FLAG, void, obj *, u32)
#define clear_flag     FW(LV_OBJ_CLEAR_FLAG, void, obj *, u32)

enum { TOP_LEFT = 1, HIDDEN = 1 };
enum { P_RADIUS = 0x0B, P_PAD_TOP = 0x10, P_BG_COLOR = 0x20, P_BG_OPA = 0x21, P_BORDER_WIDTH = 0x32, P_TEXT_COLOR = 0x55, P_TEXT_FONT = 0x57 };
/* RGB565 colors */
enum { BG = 0x0841, WHITE = 0xFFFF, AMBER = 0xFE60, GREEN = 0x47E8, GREY = 0xB596 };

#define WIRELESS RAM8(0x200003D8)
#define WARNING  OBJ(0x20001360)
/* 15 diagnostic bytes copied from aux status[0x09..0x17] -> 0x20000E7D..0x20000E8B */
#define DIAG_BASE ((volatile u8 *)0x20000E7D)

#define DIAG_MAGIC 0x4D374447u

typedef struct {
    u32 magic;
    obj *paper;
    obj *line[5];
    u8 up;
    u8 held;
    u8 seen[15];
    u8 valid;
} diag_t;

#define own ((volatile diag_t *)OWN_RAM)
_Static_assert(sizeof(diag_t) <= 0x100, "diag RAM");

static void ensure_init(void)
{
    if (own->magic != DIAG_MAGIC) {
        own->paper = 0;
        own->up = 0;
        own->held = 0;
        own->valid = 0;
        own->magic = DIAG_MAGIC;
    }
}

static int child(obj *o, obj *p) { return o && p && PARENT(o) == p; }
static void show(obj *o, int on) { if (on) clear_flag(o, HIDDEN); else add_flag(o, HIDDEN); }
static int panel_shut(void) { obj *p = OBJ(0x2000123C); return p && XY(p, 3) < 0; }
static int sheet(void)
{
    obj *v = OBJ(A_VALUE_BOX);
    return !RAM8(A_SCREEN_NO) && !WIRELESS && !(RAM8(A_FLASH_MODE) & 3) && v && OBJ(A_MAIN_SCREEN) && USER(v) && USER(v) == own->paper;
}

static obj *mk_label(obj *parent, u32 font, u32 colour, int x, int y)
{
    obj *o = FW(LV_LABEL_CREATE, obj *, obj *)(parent);
    prop(o, P_TEXT_FONT, font);
    prop(o, P_TEXT_COLOR, colour);
    align(o, TOP_LEFT, x, y);
    set_text(o, " ");
    return o;
}

static void build(obj *value_box)
{
    obj *s = OBJ(A_MAIN_SCREEN);
    obj *p = FW(LV_OBJ_CREATE, obj *, obj *)(s);
    int i;
    clear_flag(p, 0x10);                                        /* non-scrolling, keep clickable to block pass-through */
    prop(p, P_RADIUS, 0);
    prop(p, P_BORDER_WIDTH, 0);
    prop(p, P_BG_COLOR, BG);
    prop(p, P_BG_OPA, 255);
    for (i = 0; i < 4; i++) prop(p, P_PAD_TOP + i, 0);
    set_size(p, 320, 146);
    align(p, TOP_LEFT, 0, 26);

    own->line[0] = mk_label(p, FONT_20, AMBER, 10, 4);
    own->line[1] = mk_label(p, FONT_17, WHITE, 10, 34);
    own->line[2] = mk_label(p, FONT_17, WHITE, 10, 60);
    own->line[3] = mk_label(p, FONT_17, GREEN, 10, 88);
    own->line[4] = mk_label(p, FONT_17, GREY,  10, 116);

    own->paper = p;
    own->up = 1;
    own->held = 0;
    own->valid = 0;
    USER(value_box) = p;
}

static char *put_str(char *p, const char *s) { while (*s) *p++ = *s++; return p; }
static char *put_hex(char *p, u8 v)
{
    static const char H[] = "0123456789ABCDEF";
    *p++ = H[v >> 4];
    *p++ = H[v & 15];
    return p;
}
static char *put_u16(char *p, u16 v)
{
    if (v >= 10) p = put_u16(p, v / 10);
    *p++ = '0' + (v % 10);
    return p;
}

static const u16 ISO_TAB[31] = {
    6, 8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 100, 125, 160, 200,
    250, 320, 400, 500, 640, 800, 1000, 1250, 1600, 2000, 2500, 3200,
    4000, 5000, 6400
};

static char *put_iso(char *p, u8 c)
{
    *p++ = '/';
    if (c == 0) { *p++ = '-'; *p++ = '-'; }
    else if (c < 8 || c > 48) { *p++ = 'U'; *p++ = 'N'; *p++ = 'K'; }
    else {
        int th = ((int)c - 24) * 3;
        th = 12 + (th >= 0 ? th + 2 : th - 2) / 4;
        p = put_u16(p, ISO_TAB[th < 0 ? 0 : th > 30 ? 30 : th]);
    }
    return p;
}

void c_diag_screen(void)
{
    obj *v = OBJ(A_VALUE_BOX), *s = OBJ(A_MAIN_SCREEN), *warn = WARNING;
    u8 d[15];
    int i, diff = 0;
    char buf[40], *p;

    ensure_init();

    if (RAM8(A_SCREEN_NO) > 2 || !v || !s || !child(v, s)) return;

    /* Show M7 DIAG only on main TTL screen without wireless/warnings; leave M and Multi stock & unobscured */
    if (RAM8(A_SCREEN_NO) || WIRELESS || (RAM8(A_FLASH_MODE) & 3) || (child(warn, s) && !(FLAGS(warn) & HIDDEN))) {
        if (USER(v) && USER(v) == own->paper && own->up) {
            show(own->paper, 0);
            own->up = 0;
        }
        return;
    }

    if (!USER(v)) build(v);
    else if (USER(v) != own->paper) return;

    if (!own->up) {
        show(own->paper, 1);
        own->up = 1;
        own->valid = 0;
    }

    for (i = 0; i < 15; i++) {
        d[i] = DIAG_BASE[i];
        if (!own->valid || d[i] != own->seen[i]) diff = 1;
    }
    if (!diff) return;
    for (i = 0; i < 15; i++) own->seen[i] = d[i];
    own->valid = 1;

    /* Line 0: M7 DIAG  P:cnt  OK/WAIT */
    p = put_str(buf, "M7 DIAG  P:");
    p = put_u16(p, d[12]);
    p = put_str(p, d[3] ? "  OK" : "  WAIT");
    *p = 0;
    set_text(own->line[0], buf);

    /* Line 1: 1-5: B1 B2 B3 B4 B5 */
    p = put_str(buf, "1-5: ");
    for (i = 0; i < 5; i++) { if (i) *p++ = ' '; p = put_hex(p, d[i]); }
    *p = 0;
    set_text(own->line[1], buf);

    /* Line 2: 6-A: B6 B7 B8 B9 BA */
    p = put_str(buf, "6-A: ");
    for (i = 5; i < 10; i++) { if (i > 5) *p++ = ' '; p = put_hex(p, d[i]); }
    *p = 0;
    set_text(own->line[2], buf);

    /* Line 3: B4:xx ISO:xx/400 RX:nn */
    p = put_str(buf, "B4:");
    p = put_hex(p, d[3]);
    p = put_str(p, " ISO:");
    p = put_hex(p, d[1]);
    p = put_iso(p, d[1]);
    p = put_str(p, " RX:");
    p = put_u16(p, d[14]);
    *p = 0;
    set_text(own->line[3], buf);

    /* Line 4: PS:nn  PL:nn  LAST:nn */
    p = put_str(buf, "PS:");
    p = put_u16(p, d[10]);
    p = put_str(p, "  PL:");
    p = put_u16(p, d[11]);
    p = put_str(p, "  LAST:");
    p = put_u16(p, d[13]);
    *p = 0;
    set_text(own->line[4], buf);
}

void c_diag_touch(u8 *data)
{
    ensure_init();
    if (sheet() && own->up && panel_shut()) { own->held = data[0x0E] != 0; data[0x0E] = 0; }
    else if (own->held == 1) { if (!data[0x0E]) own->held = 0; data[0x0E] = 0; }
}
"""

def run(tool, *a):
    r = subprocess.run([ARM + tool, *a], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr)
        r.check_returncode()
    return r.stdout

def bl(at, target):
    off = target - (at + 4)
    assert -(1 << 24) <= off < (1 << 24) and not off & 1
    s = (off >> 24) & 1; i1, i2 = (off >> 23) & 1, (off >> 22) & 1
    return struct.pack("<HH", 0xF000 | s << 10 | (off >> 12) & 0x3FF,
                       0xD000 | (1 - (i1 ^ s)) << 13 | (1 - (i2 ^ s)) << 11 | (off >> 1) & 0x7FF)

def link(objs, org, d, extra=()):
    e, b = os.path.join(d, f"{org:x}.elf"), os.path.join(d, f"{org:x}.bin")
    run("ld", "-Ttext", hex(org), "-e", "0", "--no-warn-rwx-segments", *extra, *objs, "-o", e)
    for l in run("size", "-A", e).splitlines():
        assert not (l.split()[:1] in ([".data"], [".bss"]) and int(l.split()[1])), f"unexpected RAM section: {l}"
    run("objcopy", "-O", "binary", e, b)
    sym = {l.split()[2]: int(l.split()[0], 16) & ~1 for l in run("nm", e).splitlines() if len(l.split()) == 3}
    return open(b, "rb").read(), sym

def build():
    stock_path = os.path.join(ROOT, "firmware", "stock", "iT30ProL_V1.01.bin")
    if not os.path.exists(stock_path):
        sys.exit(f"missing: {stock_path}\nGet Godox's own file first: firmware/README.md")
    raw = open(stock_path, "rb").read()
    image, _, name = fwtool.parse(raw)
    assert hashlib.md5(image).hexdigest() == STOCK_PAYLOAD_MD5, "unexpected stock firmware MD5"

    with tempfile.TemporaryDirectory() as d:
        o = lambda n: os.path.join(d, n)
        w = lambda n, t: open(o(n), "w", encoding="utf8").write(t)
        w("aux.s", AUX_ASM)
        w("main.s", MAIN_ASM)
        w("diag.c", MAIN_C)
        w("model.h", open(os.path.join(ROOT, "src", "models", "iT30ProL_V1.01.h"), encoding="utf8").read())
        w("c.ld", "SECTIONS { .text : { *(.text .text.*) *(.rodata .rodata.*) } .data : { *(.data*) } .bss : { *(.bss*) *(COMMON) } /DISCARD/ : { *(.comment) *(.note*) *(.ARM.*) } }")

        run("as", o("aux.s"), "-o", o("aux.o"))
        run("as", o("main.s"), "-o", o("main.o"))
        run("gcc", "-mcpu=cortex-m4", "-mthumb", "-mfloat-abi=soft", "-Os", "-ffreestanding",
            "-fno-builtin", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-fno-jump-tables",
            "-fno-tree-loop-distribute-patterns", "-Wall", "-Wextra", "-Werror", "-I", d,
            "-c", o("diag.c"), "-o", o("diag.o"))

        ax, a = link([o("aux.o")], AUX_CODE, d)
        cc, c = link([o("diag.o")], MAIN_CODE, d, ("-T", o("c.ld")))
        m_at = MAIN_CODE + len(cc) + 15 & ~15
        mn, m = link([o("main.o")], m_at, d, [
            f"--defsym=c_diag_screen=0x{c['c_diag_screen'] | 1:x}",
            f"--defsym=c_diag_touch=0x{c['c_diag_touch'] | 1:x}",
        ])

    assert AUX_CODE + len(ax) <= AUX_RUN + 0x8000, "aux code too big"
    assert m_at + len(mn) <= 0x080AC000, "main code too big"

    patches = [
        ("aux", 0x08002754, H("082b"), H("0e2b"), "pulse decoder: 'answer' = counts 14-27"),
        ("aux", 0x08002738, H("ff29"), H("5029"), "pulse decoder: give up after 80 counts (~360 us)"),
        ("aux", 0x080027C0, H("1738"), H("1c38"), "pulse decoder: 'camera sends' from count 28"),
        ("aux", 0x080027C2, H("1328"), H("0e28"), "pulse decoder: 'camera sends' = counts 28-42"),
        ("aux", 0x08002748, H("28788021"), bl(0x08002748, a["log_pulse"]), "record CLOCK pulse counts"),
        ("aux", 0x080045D0, H("c0b23870"), bl(0x080045D0, a["log_rx"]), "latch max SPI RX byte count inside SPI RX ISR"),
        ("aux", 0x08005E1C, H("214b0022"), bl(0x08005E1C, a["b0_diag"]), "copy 10 camera bytes + 5 diag stats into status"),
        ("aux", 0x08004F52, bl(0x08004F52, 0x080055F8), bl(0x08004F52, a["boot_diag"]), "init diag RAM and force initial status send"),
        ("aux", 0x0800514E, bl(0x0800514E, 0x080055F8), bl(0x0800514E, a["mark_diag"]), "preserve diag diff in LAST[0x09..0x17]"),
        ("aux", 0x0800519E, bl(0x0800519E, 0x080055F8), bl(0x0800519E, a["mark_diag"]), "preserve diag diff in LAST[0x09..0x17] (no digital cam)"),
        ("aux", AUX_CODE, b"\xff" * len(ax), ax, "aux diagnostic code"),
        ("main", 0x08044A0A, H("18bf"), H("00bf"), "run screen hook in Multi too (so overlay hides)"),
        ("main", 0x08044A0C, bl(0x08044A0C, 0x0800E8B8), bl(0x08044A0C, m["diag_screen"]), "diagnostic screen overlay"),
        ("main", 0x08040B80, (0x0804F848 | 1).to_bytes(4, "little"), (m["diag_touch"] | 1).to_bytes(4, "little"), "block touch on diagnostic screen"),
        ("main", MAIN_CODE, b"\xff" * len(cc), cc, "main diagnostic C code"),
        ("main", m_at, b"\xff" * len(mn), mn, "main diagnostic trampoline"),
    ]

    img = bytearray(image)
    for chip, at, old, new, why in patches:
        off = AUX_FILE + at - AUX_RUN if chip == "aux" else at - MAIN_RUN
        assert img[off:off + len(old)] == old and len(old) == len(new), \
            f"{chip} {at:08X}: expected {old[:8].hex()}, found {img[off:off + 8].hex()}"
        img[off:off + len(new)] = new
        print(f"  {chip:4} {at:08X} {len(new):5} bytes  {why}")

    done = fwtool.pack(bytes(img), name)
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    out_path = os.path.join(ROOT, "out", "iT30ProL_V1.01_m7-diag.bin")
    open(out_path, "wb").write(done)
    print(f"  wrote {out_path} (MD5 {hashlib.md5(done).hexdigest()})")
    return raw[:0xA8000], done[:0xA8000], a, {**m, **c}, out_path

if __name__ == "__main__":
    build()
