/* The Leica look for TTL, M6, M7, CLE, M and Multi, touch off on the main screen, and M6 / M7 / CLE as modes of their own (TTL > M6 > M7 > CLE > M > Multi).
 * Stock's mode number stays 0 (TTL) in M6, M7 and CLE; "picked" is a word of ours. It only decides whether film() in main.s may give a film burst and what
 * the screen says. Godox's own screen keeps running under ours. LVGL v8 by the stock addresses. */
#include "model.h"
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef struct obj obj;
#include "look_fonts.h"
#define RAM8(a) (*(volatile u8 *)(a))
#define OBJ(a) (*(obj *volatile *)(a))
#define FW(a, ret, ...) ((ret (*)(__VA_ARGS__))((a) | 1u))
#define USER(o) (*(obj **)((u8 *)(o) + 0x10))                    /* lv_obj_t.user_data */
#define PARENT(o) (*(obj **)((u8 *)(o) + 4))
#define XY(o, i) (((volatile short *)((u8 *)(o) + 0x14))[i])     /* x1 y1 x2 y2 */
#define FLAGS(o) (*(u32 *)((u8 *)(o) + 0x1C))                    /* lv_obj_t.flags */
#define TEXT(o) (*(const char **)((u8 *)(o) + 0x24))             /* lv_label_t.text */
#define prop(o, id, v) FW(LV_OBJ_SET_LOCAL_STYLE_PROP, void, obj *, int, u32, u32)(o, id, v, 0)
#define set_text FW(LV_LABEL_SET_TEXT, void, obj *, const char *)
#define align FW(LV_OBJ_ALIGN, void, obj *, int, int, int)
#define set_size FW(LV_OBJ_SET_SIZE, void, obj *, int, int)
#define add_flag FW(LV_OBJ_ADD_FLAG, void, obj *, u32)
#define clear_flag FW(LV_OBJ_CLEAR_FLAG, void, obj *, u32)
#define save_soon FW(STOCK_SAVE_SOON, void, void)
enum { TOP_LEFT = 1, TOP_MID = 2, TOP_RIGHT = 3, CENTER = 9, HIDDEN = 1 };
enum { P_RADIUS = 0x0B, P_PAD_TOP = 0x10, P_BG_COLOR = 0x20, P_BG_OPA, P_BORDER_COLOR = 0x30, P_BORDER_OPA, P_BORDER_WIDTH, P_TEXT_COLOR = 0x55, P_TEXT_FONT = 0x57 };
enum { WHITE = 0xFFFF, GREY = 0xA536, DIM = 0x5AED, RED = 0xF9C5, BAR = 0x2146, LINE = 0x52CD };
#define TITLE OBJ(0x20000718)                                    /* stock's "TTL", "M" ... in the top bar */
#define WARNING OBJ(0x20001360)                                  /* stock's large symbol in the middle of the main screen, normally hidden */
#define TILES OBJ(0x200006EC)                                    /* what the panel's six buttons lie on */
#define FILM_FLAG RAM8(0x20000E8B)                               /* from the hot-shoe chip, flash in TTL: A5 = M6 TTL, A7 = Leica M7, C1 = silent camera */
#define SHOE_ISO RAM8(0x20000E8A)                                /* the M6 TTL / M7's film speed: 24 = ISO 100, 4 per stop; 0 = none since power-on */
#define COMP RAM8(0x200005AB)                                    /* sixths of a stop, stored backwards: +1.0 on the screen is -6 */
#define WIRELESS RAM8(0x200003D8)
#define REACH_ON RAM8(0x200000AB)                                /* Godox's reach for a digital camera: 1 = known, */
#define REACH_FROM RAM8(0x200000A8)                              /* from, to: 0 ... 108 over its scale */
#define REACH_TO RAM8(0x200000A9)
#define MULTI_POWER RAM8(0x2000059C)                             /* Multi has a power of its own, counted as A_POWER */
#define TIMES RAM8(0x2000056E)                                   /* Multi: how many, how fast, and what SET has picked for the wheel (4 how many, 3 how fast, else the power) */
#define HERTZ RAM8(0x2000056F)
#define SELECTED RAM8(0x200005A5)

typedef struct {                                                 /* above the stack; random at power-on, set by c_load or c_defaults before the first screen */
    u32 picked;                                                  /* M6WORD, M7WORD, CLEWORD or neither; main.s reads it at every shot */
    u8 iso, old_iso;                                             /* the film speed in use, the camera's code; kept in the settings */
    u8 up;                                                       /* our screen is shown */
    u8 held;                                                     /* a finger that came down while touch was off has not been lifted yet */
    u32 seen0;                                                   /* what the screen was made from */
    obj *paper, *iso_label, *num[4];                             /* only believed while VALUE_BOX carries paper */
    obj *sub[4], *div[3], *title, *big, *frac, *scale, *mark, *lo, *hi, *bar, *note, *reach;
    u32 seen1, seen2;
} own_t;
#define own ((volatile own_t *)0x2001FC00)
_Static_assert(sizeof(own_t) <= 0x100, "our RAM");
#ifndef HAS_M7
#define HAS_M7 1
#endif
#define M6WORD 0x364D5F4Eu
#define M7WORD 0x374D5F4Eu
#define CLEWORD 0x454C435Fu
enum { NONE, M6, CLE, M7, TTL, M, MULTI };                       /* 0-3: what is picked, also the value in the settings record */
enum { TABLE, RULER, WORDS, PAIR };                              /* what the bar shows */
enum { SPARE = 41 };                                             /* record bytes 41-45: stock uses bit 0 only */
#define RECORD (A_PACKED - 80)

static const char MODE_NAME[7][6] = { "", "M6", "CLE", "M7", "TTL", "M", "Multi" };
static int iso_ok(int c) { return c >= 8 && c <= 48; }           /* ISO 6 ... 6400 */
static int picked(void) { u32 p = own->picked; return p == M6WORD ? M6 : (HAS_M7 && p == M7WORD) ? M7 : p == CLEWORD ? CLE : NONE; }
static int kind(void) { int m = RAM8(A_FLASH_MODE) & 3, p = picked(); return m == 0 ? (p ? p : TTL) : m == 1 ? M : MULTI; }

static void fresh(void) { own->up = own->held = 0; own->seen0 = own->seen1 = own->seen2 = ~0u; }
void c_load(void)
{
    int c = RAM8(RECORD + SPARE + 1) >> 1, p = RAM8(RECORD + 1) & 3 ? NONE : RAM8(RECORD + SPARE) >> 1;
    own->picked = p == M6 ? M6WORD : (HAS_M7 && p == M7) ? M7WORD : p == CLE ? CLEWORD : 0;
    own->iso = own->old_iso = iso_ok(c) ? c : 24;
    own->paper = 0; fresh();
}
void c_defaults(void)                                            /* the screen may be up (factory reset): its handles are left alone, build() starts them afresh with every new value box */
{
    own->picked = 0; own->iso = own->old_iso = 24; own->held = 0; own->seen0 = ~0u;
}
void c_pack(u8 *b)
{
    b[SPARE] = (b[SPARE] & 1) | picked() << 1;
    b[SPARE + 1] = (b[SPARE + 1] & 1) | (iso_ok(own->iso) ? own->iso << 1 : 0);
}

/* ---- drawing */
static void show(obj *o, int on) { if (on) clear_flag(o, HIDDEN); else add_flag(o, HIDDEN); }
static void tint(obj *o, u32 c) { prop(o, P_TEXT_COLOR, c); }
static obj *label(obj *parent, u32 font, u32 colour, const char *t)
{
    obj *o = FW(LV_LABEL_CREATE, obj *, obj *)(parent);
    prop(o, P_TEXT_FONT, font); tint(o, colour); set_text(o, t);
    return o;
}
static void no_pad(obj *o) { int i; for (i = 0; i < 4; i++) prop(o, P_PAD_TOP + i, 0); }
static obj *box(obj *parent, int x, int y, int w, int h, u32 colour, int radius)
{
    obj *o = FW(LV_OBJ_CREATE, obj *, obj *)(parent);
    clear_flag(o, 0x12);                                         /* neither clickable nor scrolling */
    prop(o, P_RADIUS, radius); prop(o, P_BORDER_WIDTH, 0); prop(o, P_BG_COLOR, colour); prop(o, P_BG_OPA, 255); no_pad(o);
    set_size(o, w, h); align(o, TOP_LEFT, x, y);
    return o;
}
enum { TOP = 26 };                                               /* our sheet starts here; the bar above keeps Godox's symbols */
static void build(obj *value_box)
{
    obj *s = OBJ(A_MAIN_SCREEN), *p = box(s, 0, TOP, 320, 172 - TOP, 0, 0), *b; int i;
    own->big = label(p, F_BIG, WHITE, " "); own->frac = label(p, F_NAME, WHITE, " ");
    own->scale = label(p, F_DRAW, GREY, " "); align(own->scale, TOP_LEFT, 69, 76 - TOP);
    own->lo = label(p, F_ENDS, GREY, " "); align(own->lo, TOP_RIGHT, -258, 87 - UP_ENDS - TOP);
    own->hi = label(p, F_ENDS, GREY, " "); align(own->hi, TOP_LEFT, 258, 87 - UP_ENDS - TOP);
    own->mark = box(p, 0, 73 - TOP, 4, 15, RED, 0);
    own->bar = b = box(p, 10, 102 - TOP, 300, 62, BAR, 8);
    own->reach = box(b, 0, 17, 4, 4, WHITE, 0);
    own->note = label(b, F_NOTE, GREY, " ");
    for (i = 0; i < 4; i++) { own->num[i] = label(b, F_NUM, WHITE, " "); own->sub[i] = label(b, F_BOLD, GREY, " "); if (i < 3) own->div[i] = box(b, 75 + 75 * i, 10, 1, 42, LINE, 0); }
    own->title = label(s, F_NAME, WHITE, " "); align(own->title, TOP_LEFT, 12, 21 - UP_NAME);
    own->iso_label = label(s, F_ISO, WHITE, " ");
    own->paper = p; fresh(); own->up = 1;
    USER(value_box) = p;
}
static char *digits(char *t, int v) { if (v > 9) t = digits(t, v / 10); *t++ = '0' + v % 10; return t; }
static int width(const char *t, const u8 *adv) { int w = 0; for (; *t; t++) w += adv[*t - '+']; return w; }

static const u16 ROOT[20] = { 1000, 1035, 1072, 1110, 1149, 1189, 1231, 1275, 1320, 1366, 1414, 1464, 1516, 1569, 1625, 1682, 1741, 1803, 1866, 1932 };   /* 2^(k/20) */
static const u16 ISO[31] = { 6, 8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 100, 125, 160, 200, 250, 320, 400, 500, 640, 800, 1000, 1250, 1600, 2000, 2500, 3200, 4000, 5000, 6400 };

static void column(int i, int x, const char *number, const char *name, u32 colour)
{
    set_text(own->num[i], number); tint(own->num[i], colour); align(own->num[i], TOP_MID, x, 31 - UP_NUM);
    set_text(own->sub[i], name); align(own->sub[i], TOP_MID, x, 52 - UP_BOLD);
}
/* Farthest distance in M6/M7 (all of the light), the one right distance in M. light = tenths of a stop against ISO 100, full power. */
/* gn = guide number in tenths, metres, ISO 100: set by src/build.py, one for the bare head and one for the wide panel */
static void distances(int light, int gn)
{
    static const char STOP[4][4] = { "F2", "F4", "F8", "F16" };
    char t[8], *e; int i, mm, n = light + 200;
    mm = gn * 50 * ROOT[n % 20] / 1000;                          /* at f/2, ten stops too much ... */
    mm = (mm << (n / 20)) >> 10;                                 /* ... taken back: a stop is the square root of two */
    for (i = 0; i < 4; i++) {
        int dm = (mm + 50) / 100;
        if (dm < 100) { e = digits(t, dm / 10); *e++ = '.'; e = digits(e, dm % 10); }
        else { int m = (mm + 500) / 1000; e = digits(t, m > 99 ? 99 : m); }
        *e++ = 'm'; *e = 0;
        column(i, 75 * i - 112, t, STOP[i], WHITE);
        mm = (mm + 1) / 2;
    }
}
static void iso_text(void)
{
    char t[12]; int th = (own->iso - 24) * 3;
    th = 12 + (th >= 0 ? th + 2 : th - 2) / 4;
    t[0] = 'I'; t[1] = 'S'; t[2] = 'O'; t[3] = ' '; *digits(t + 4, ISO[th < 0 ? 0 : th > 30 ? 30 : th]) = 0;
    set_text(own->iso_label, t);
}
static void number(int power, int v)                             /* power in tenths of a stop under full, or v = compensation in sixths */
{
    char t[8], f[8], *e = t; int x; f[0] = 0;
    if (power >= 0) {
        int s = (power + 9) / 10, rest = s * 10 - power;         /* as Godox writes it: 1/128 +0.3 */
        *e++ = '1'; *e++ = '/'; e = digits(e, 1 << s);
        if (rest) { f[0] = '+'; f[1] = '0'; f[2] = '.'; f[3] = '0' + rest; f[4] = 0; }
        x = (21 - (power * 3 + 5) / 10) * 180 / 21;
    } else {
        int a = v < 0 ? -v : v;
        if (a) { *e++ = v < 0 ? '-' : '+'; e = digits(e, a / 6); *e++ = '.'; *e++ = "037"[a % 6 / 2]; } else *e++ = '0';
        x = 90 + 5 * v;
    }
    *e = 0;
    set_text(own->big, t); align(own->big, TOP_MID, 0, 67 - UP_BIG - TOP);
    set_text(own->frac, f); align(own->frac, TOP_LEFT, 160 + width(t, ADV_BIG) / 2 + 5, 67 - UP_NAME - TOP);
    set_text(own->scale, power >= 0 ? "p" : "e"); set_text(own->lo, power >= 0 ? "1/128" : "-3"); set_text(own->hi, power >= 0 ? "1/1" : "+3");
    align(own->mark, TOP_LEFT, 68 + (x < 0 ? 0 : x > 180 ? 180 : x), 73 - TOP);
}

/* ---- the panel: outlines and names on Godox's six buttons */
static int child(obj *o, obj *parent) { return o && parent && PARENT(o) == parent; }
static void panel(void)
{
    static const struct { u16 tile; char name[14]; } T[6] = { { 0x1278, "Lock" }, { 0x1294, "Wireless role" }, { 0x1240, "Radio" }, { 0x125C, "Menu" }, { 0x12B0, "High-speed" }, { 0x12CC, "Mode" } };
    int i, k; obj *t, *icon, *n;
    for (i = 0; i < 6; i++) {
        t = OBJ(0x20000000u + T[i].tile); icon = OBJ(0x20000008u + T[i].tile);
        if (!child(t, TILES) || !child(icon, t)) continue;
        if (!USER(t)) {
            prop(t, P_BG_OPA, 0); prop(t, P_RADIUS, 8); prop(t, P_BORDER_WIDTH, 1); prop(t, P_BORDER_COLOR, LINE); prop(t, P_BORDER_OPA, 255); no_pad(t);
            align(icon, CENTER, 0, -7);
            if (i == 1) for (k = 0; k < 2; k++) if (child(OBJ(0x200012A0 + 4 * k), t)) align(OBJ(0x200012A0 + 4 * k), CENTER, 0, -7);
            n = label(t, F_TEXT, GREY, T[i].name); align(n, TOP_MID, 0, 63 - UP_TEXT);
            if (i == 5) { USER(icon) = label(t, F_MODE, WHITE, " "); }
            USER(t) = n;
        }
        if (i == 4) tint(USER(t), RAM8(A_FLASH_MODE) & 0x10 ? GREY : DIM);
        if (i == 5 && (n = USER(icon))) {                        /* wireless has names of its own there ("Gr"): stock's label */
            const char *s = MODE_NAME[kind()], *was = TEXT(n);
            show(icon, WIRELESS != 0); show(n, !WIRELESS);
            for (k = 0; s[k] && s[k] == was[k]; k++) ;
            if (s[k] != was[k]) { set_text(n, s); align(n, TOP_MID, 0, 39 - UP_MODE); }
        }
    }
}
int c_cycle(int wireless)                                        /* the mode button, now in TTL, M6, (M7) or CLE. 1 = stay in stock's TTL */
{
    if (wireless) return 0;
    if (own->picked == CLEWORD) { own->picked = 0; return 0; }   /* CLE > M: stock does the rest */
    own->picked = own->picked == M6WORD ? (HAS_M7 ? M7WORD : CLEWORD) : own->picked == M7WORD ? CLEWORD : M6WORD;
    panel(); save_soon();
    return 1;
}
void c_button(void) { panel(); }

/* ---- the main screen */
static int leftmost(obj *s)                                      /* where Godox's symbols in the top bar begin */
{
    static const u8 S[8] = { 0xF4, 0xF8, 0xFC, 0x00, 0x04, 0x10, 0x14, 0x1C };
    int i, x = 320;
    for (i = 0; i < 8; i++) {
        obj *o = OBJ(0x20000600u + S[i] + (S[i] < 0x80 ? 0x100 : 0));
        if (child(o, s) && !(FLAGS(o) & HIDDEN) && TEXT(o) && TEXT(o)[0] && XY(o, 0) >= 100 && XY(o, 0) < x) x = XY(o, 0);
    }
    return x;
}
static int sheet(void) { obj *v = OBJ(A_VALUE_BOX); return !RAM8(A_SCREEN_NO) && !WIRELESS && v && OBJ(A_MAIN_SCREEN) && USER(v) && USER(v) == own->paper; }   /* ours, and alive */

void c_screen(void)
{
    obj *v = OBJ(A_VALUE_BOX), *s = OBJ(A_MAIN_SCREEN), *title = TITLE, *warning = WARNING;
    int mode = RAM8(A_FLASH_MODE), shoe = SHOE_ISO, flag = FILM_FLAG, cam = RAM8(A_CAMERA) == 1, live = iso_ok(shoe), k, leica, low, ready, i, left, power, comp, times = TIMES, hertz = HERTZ, sel = SELECTED, wide = RAM8(A_GN_LOW) != 0;   /* one look: a packet may change them at any moment */
    u32 a, b, c = 0;
    if ((mode & 3) && picked()) own->picked = 0;                 /* left for another mode, by whatever way */
    if (!iso_ok(own->iso)) own->iso = own->old_iso = 24;
    if (live) {
        own->iso = shoe;
        if (own->iso != own->old_iso) { own->old_iso = own->iso; save_soon(); }
    }
    if (RAM8(A_SCREEN_NO) > 2) return;
    panel();
    if (!v || !s || !child(v, s)) return;
    if (!child(title, s)) title = 0;                             /* a stale handle: hands off */
    if (RAM8(A_SCREEN_NO) || WIRELESS || (child(warning, s) && !(FLAGS(warning) & HIDDEN))) {   /* Godox's own screens */
        if (USER(v) && USER(v) == own->paper && own->up) { show(own->paper, 0); show(own->title, 0); show(own->iso_label, 0); if (title) show(title, 1); own->up = 0; }
        return;
    }
    if (!USER(v)) build(v);
    else if (USER(v) != own->paper) return;                      /* not ours: hands off */
    if (!own->up) { show(own->paper, 1); show(own->title, 1); own->up = 1; own->seen0 = ~0u; }
    if (title && !(FLAGS(title) & HIDDEN)) show(title, 0);

    k = kind(); leica = k == M6 || k == M7;
    ready = k == M6 ? flag == 0xA5 : k == M7 ? flag == 0xA7 : k == CLE ? flag == 0xC1 : 1;
    low = leica ? TABLE : k == CLE ? WORDS : k == MULTI ? PAIR : k == TTL || cam ? RULER : mode & 0x10 ? WORDS : TABLE;
    comp = -(int)(signed char)COMP; comp = comp > 18 ? 18 : comp < -18 ? -18 : comp;
    power = k == MULTI ? MULTI_POWER : RAM8(A_POWER); if (power > 70) power = 70;
    left = leftmost(s);
    a = k | low << 3 | ready << 5 | live << 6 | wide << 7 | own->iso << 8 | (sel & 7) << 16 | left << 19;
    b = (comp & 255) | power << 8 | times << 16 | (u32)hertz << 24;
    if (low == RULER && REACH_ON == 1) c = 0x10000 | REACH_FROM << 8 | REACH_TO;
    if (a == own->seen0 && b == own->seen1 && c == own->seen2) return;
    own->seen0 = a; own->seen1 = b; own->seen2 = c;

    set_text(own->title, MODE_NAME[k]); tint(own->title, !ready ? DIM : leica ? RED : WHITE);
    i = (leica || (k == M && !cam)) && left > 170;               /* the film speed: where the distances use it, if the symbols leave room */
    show(own->iso_label, i);
    if (i) { iso_text(); tint(own->iso_label, live ? WHITE : DIM); align(own->iso_label, TOP_RIGHT, left - 10 - 320, 21 - UP_ISO); }

    if (k == CLE) { set_text(own->big, "TTL"); set_text(own->frac, ""); align(own->big, TOP_MID, 0, 77 - UP_BIG - TOP); tint(own->big, ready ? WHITE : DIM); }
    else { number(k == M || k == MULTI ? power : -1, comp); tint(own->big, WHITE); }
    i = k != CLE; show(own->scale, i); show(own->lo, i); show(own->hi, i); show(own->mark, i);
    prop(own->mark, P_BG_COLOR, k == MULTI && (sel == 3 || sel == 4) ? GREY : RED);  /* red = what the wheel sets */

    for (i = 0; i < 4; i++) { int on = low == TABLE || (low == PAIR && i < 2); show(own->num[i], on); show(own->sub[i], on); if (i < 3) show(own->div[i], low == TABLE || (low == PAIR && i == 1)); }
    show(own->note, low == RULER || low == WORDS); show(own->reach, 0);
    if (low == TABLE) distances((own->iso - 24) * 10 / 4 + (leica ? -comp * 10 / 6 : -power), wide ? GUIDE_WIDE : GUIDE);
    else if (low == PAIR) {
        char t[8]; *digits(t, times) = 0; column(0, -75, t, "TIMES", sel == 4 ? RED : WHITE); *digits(t, hertz) = 0; column(1, 75, t, "HZ", sel == 3 ? RED : WHITE);
    } else if (low == RULER) {
        prop(own->note, P_TEXT_FONT, F_DRAW); set_text(own->note, "r"); align(own->note, TOP_LEFT, 19, 19);
        if (c) {                                                 /* the reach: on Godox's scale of 260 px 0.5 m is at 10 and 9 m at 250, on ours at 30 and 260 */
            int x0 = 30 + ((int)(c >> 8 & 255) * 259 / 108 - 10) * 230 / 240, x1 = 30 + ((int)(c & 255) * 259 / 108 - 10) * 230 / 240;
            if (x0 < 20) x0 = 20;
            if (x1 > 270) x1 = 270;
            if (x1 > x0) { set_size(own->reach, x1 - x0, 4); align(own->reach, TOP_LEFT, x0, 23); show(own->reach, 1); }
        }
        set_text(own->sub[3], "m"); align(own->sub[3], TOP_MID, 136, 43 - UP_BOLD); show(own->sub[3], 1);
    } else {
        prop(own->note, P_TEXT_FONT, F_NOTE); set_text(own->note, k == M ? "High-speed sync" : ready ? "Camera dial at A" : "Switch the flash off and on"); align(own->note, TOP_MID, 0, 38 - UP_NOTE);
    }
}

/* ---- touch and wheel */
static int panel_shut(void) { obj *p = OBJ(0x2000123C); return p && XY(p, 3) < 0; }
void c_touch(u8 *data)                                           /* after stock's read of the finger: x, y, and at 0x0E 1 = down */
{
    if (sheet() && own->up && panel_shut()) { if (own->held == 2 && data[0x0E]) return; own->held = data[0x0E] != 0; data[0x0E] = 0; }
    else if (own->held == 1) { if (!data[0x0E]) own->held = 0; data[0x0E] = 0; }   /* it was there before the panel came: lift it first */
    else own->held = data[0x0E] ? 2 : 0;                         /* it went down in the panel: stays Godox's until lifted, also if MENU shuts the panel meanwhile */
}
void c_wheel(int clicks, int up)                                 /* in CLE the compensation can't be seen or sent: the wheel leaves it alone, everything else as stock (it also wakes the screen) */
{
    u8 was = COMP; int hold = kind() == CLE && sheet() && own->up && panel_shut();
    if (up) FW(STOCK_UP, void, int)(clicks); else FW(STOCK_DOWN, void, int)(clicks);
    if (hold) COMP = was;
}
