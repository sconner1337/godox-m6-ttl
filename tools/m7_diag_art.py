#!/usr/bin/env python3
"""Generate camera-manual-style SVG and 2x PNG illustrations for docs/m7-diagnostic.md.

    python tools/m7_diag_art.py

Needs: fonttools, Pillow, and ImageMagick 7 (`magick` on PATH, for the 2x PNG plate).

Outputs:
  docs/img/m7-diag-upgrade.svg   Step 1: Enter Upgrade mode + stock MENU panel check
  docs/img/m7-diag-screens.svg   Annotated diagnostic screens (WAIT vs OK on Leica M7)
  docs/img/m7-diag-camera.png    Step 2: Leica M7 + iT30Pro L mounting & half-press plate (2x PNG)

All text is converted to SVG <path> outlines using the repo's Blinker (OFL) font so
every viewer (GitHub, VS Code, browsers, Quick Look) renders identically.
"""
import os, shutil, subprocess, sys, tempfile
from xml.sax.saxutils import escape
from PIL import Image
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "img")
FACE = {
    4: TTFont(os.path.join(ROOT, "src", "shared", "font", "Blinker-Regular.ttf")),
    6: TTFont(os.path.join(ROOT, "src", "shared", "font", "Blinker-SemiBold.ttf")),
}

# Palette (camera-manual technical sheet aesthetic matching docs/img/*.svg)
PAPER   = "#f4f5f6"
CARD    = "#ffffff"
RULE    = "#d7dcdf"
INK     = "#15181a"
SOFT    = "#5a636a"
ACCENT  = "#d92d20"     # Leica red callout badges & leader accents
LCD_BG  = "#08090a"
LCD_GRN = "#3ce84c"
LCD_AMB = "#ffcc00"
LCD_WHT = "#ffffff"
LCD_GRY = "#b0b6bc"
LINE_DK = "#24282c"


def text(x, y, s, size, weight=6, fill=INK, at="l"):
    f = FACE[weight]
    k = size / f["head"].unitsPerEm
    cmap = f.getBestCmap()
    gs = f.getGlyphSet()
    names = [cmap.get(ord(c), ".notdef") for c in s]
    w = sum(gs[n].width for n in names) * k
    x -= {"l": 0, "m": w / 2, "r": w}[at]
    d = []
    for n in names:
        p = SVGPathPen(gs, lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        gs[n].draw(TransformPen(p, (k, 0, 0, -k, x, y)))
        d.append(p.getCommands())
        x += gs[n].width * k
    return f'<path fill="{fill}" d="{"".join(d)}"/>'


def rect(x, y, w, h, fill="none", r=0, stroke=None, sw=1.5, extra=""):
    st = f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke else ""
    rx = f' rx="{r:g}"' if r else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{rx}{st} {extra}/>'


def line(x1, y1, x2, y2, stroke=INK, sw=1.5, extra=""):
    return f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{stroke}" stroke-width="{sw:g}" {extra}/>'


def poly(pts, stroke=INK, sw=1.5, fill="none", extra=""):
    d = "M" + "L".join(f"{x:g} {y:g}" for x, y in pts)
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def badge(cx, cy, num, r=12, fill=ACCENT):
    return (
        f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}" fill="{fill}"/>'
        + text(cx, cy + 5.5, str(num), 15, 6, "#fff", "m")
    )


def arrow_head(x, y, direction="r", color=ACCENT, size=6):
    if direction == "r":
        pts = [(x, y), (x - size, y - size * 0.65), (x - size, y + size * 0.65)]
    elif direction == "l":
        pts = [(x, y), (x + size, y - size * 0.65), (x + size, y + size * 0.65)]
    elif direction == "d":
        pts = [(x, y), (x - size * 0.65, y - size), (x + size * 0.65, y - size)]
    else:
        pts = [(x, y), (x - size * 0.65, y + size), (x + size * 0.65, y + size)]
    return f'<polygon points="{" ".join(f"{px:g},{py:g}" for px, py in pts)}" fill="{color}"/>'


def save_svg(name, w, h, body, label):
    s = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}" role="img" aria-label="{escape(label, {chr(34): "&quot;"})}">\n'
        f'{body}\n</svg>\n'
    )
    path = os.path.join(OUT, name + ".svg")
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(s)
    print(f"wrote {path} ({len(s) // 1024} KB)")


# ---- Reusable stylized camera-manual Godox iT30Pro L rear render (in mm coords: 65w x 45h)
def flash_rear(x, y, scale, lcd_inner, highlight=None, usb_plug=False, power_lit=True):
    """Technical manual style rear view of the Godox iT30Pro L.
    Matches real hardware (docs/img/godox-on-m6ttl.jpg) and tools/art.py coordinates.
    highlight: None | 'menu' | 'power'
    """
    o = ""
    # Hot-shoe foot underneath (offset slightly right like real hardware)
    o += rect(27, 38, 21, 3.2, "#e3e6e8", 0.6, LINE_DK, 0.45)
    o += rect(25, 40.5, 25, 3.0, "#cfd4d8", 0.7, LINE_DK, 0.45)
    o += rect(28, 43.3, 19, 1.7, "#b6bcc2", 0.4, LINE_DK, 0.45)

    # Top control wheel / dial (right side)
    o += rect(41, -0.7, 15, 1.3, "#cfd4d8", 0, LINE_DK, 0.4)
    o += rect(38, -4.0, 21.4, 3.6, "#dfe3e6", 0.8, LINE_DK, 0.5)
    for i in range(18):
        rx = 39.2 + i * 1.12
        o += line(rx, -3.7, rx, -0.7, "#767e85", 0.35)

    # Main rear housing silhouette (clean technical manual shading + crisp outline)
    o += (
        '<path d="M5.2 0H59.8Q61.6 0 62.4 1.6L64.6 6.4Q65 7.2 65 8.2V34Q65 38 61 38H4'
        'Q0 38 0 34V8.2Q0 7.2 .4 6.4L2.6 1.6Q3.4 0 5.2 0Z" '
        f'fill="#eceff1" stroke="{LINE_DK}" stroke-width="0.65"/>'
    )
    o += line(0.8, 6.2, 64.2, 6.2, "#b5bdc3", 0.35)

    # Left side USB-C port notch indicator
    o += rect(-0.5, 11.2, 1.2, 4.6, "#3a4045", 0.4)

    # Screen bezel + 320x172 LCD inner canvas (45.6mm x 24.5mm -> scale 0.1425)
    o += rect(3.4, 8.6, 48.6, 27.0, "#121417", 2.0, LINE_DK, 0.55)
    o += f'<g transform="translate(5.0 9.9) scale(0.1425)">{lcd_inner}</g>'

    # Three right-hand physical buttons: SET, MENU, Power/Flash
    def btn(by, fill, stroke=LINE_DK, sw=0.45):
        return rect(54.4, by, 7.0, 4.5, fill, 1.2, stroke, sw)

    o += btn(10.0, "#d8dde1")
    o += btn(18.4, "#fbd6d3" if highlight == "menu" else "#d8dde1",
             ACCENT if highlight == "menu" else LINE_DK,
             0.95 if highlight == "menu" else 0.45)
    o += btn(27.0, "#38c963" if power_lit else "#c4ccd1",
             ACCENT if highlight == "power" else LINE_DK,
             0.95 if highlight == "power" else 0.45)

    # Button labels matching real iT30Pro L (exact power/flash icon from tools/art.py)
    o += text(57.9, 16.9, "SET", 2.0, 6, LINE_DK, "m")
    o += text(57.9, 25.4, "MENU", 2.0, 6, ACCENT if highlight == "menu" else LINE_DK, "m")
    # Real power/slash/lightning symbol below the bottom button
    o += (
        f'<g stroke="{LINE_DK}" stroke-width="0.34" stroke-linecap="round" fill="none">'
        '<path d="M55.7 32.8A.9.9 0 1 0 56.9 32.8M56.3 32.2V33.3"/>'
        '<path d="M57.6 34.3L58.4 32.3"/>'
        '</g>'
        f'<path d="M60.1 32.1L58.9 33.6H59.7L59.3 34.8L60.6 33.2H59.8Z" fill="{LINE_DK}"/>'
    )

    # Optional USB-C cable plugging into left side
    if usb_plug:
        o += rect(-11.5, 10.7, 7.2, 5.6, "#dfe4e8", 0.9, LINE_DK, 0.55)
        o += rect(-4.4, 11.7, 3.2, 3.6, "#b8c0c7", 0.3, LINE_DK, 0.45)
        o += poly([(-11.5, 13.5), (-18.5, 13.5)], LINE_DK, 1.4)
        o += text(-8.0, 14.3, "USB", 1.8, 6, LINE_DK, "m")
        # Plug-in motion arrow
        o += line(-10.5, 8.2, -2.8, 8.2, ACCENT, 0.65)
        o += f'<polygon points="-1.4,8.2 -3.6,7.0 -3.6,9.4" fill="{ACCENT}"/>'

    return f'<g transform="translate({x:g} {y:g}) scale({scale:g})">{o}</g>'


# ---- Reusable 320x172 LCD screens ----
def lcd_top_bar(mode="TTL", mode_color=LCD_GRN):
    o = rect(0, 0, 320, 172, LCD_BG)
    o += text(14, 22, mode, 24, 6, mode_color)
    # Battery icon top-right
    o += rect(280, 6, 26, 15, "none", 3.5, "#fff", 1.7)
    for i in range(3):
        o += rect(284 + 7 * i, 9.5, 5, 8, "#fff", 1)
    o += rect(307.5, 10.5, 2.2, 6, "#fff", 0.8)
    return o


def lcd_diag(p_cnt=0, status="WAIT", b15="00 00 00 00 00", b6a="00 00 00 00 00",
             b4="00", iso="00/--", rx=0, ps=0, pl=0, last=0):
    """Matches real rendered firmware (iso_400.png / iso_wait.png):
    Line 0 in FONT_20 SemiBold amber; Lines 1-4 in FONT_17 Regular.
    """
    o = lcd_top_bar("TTL", LCD_GRN)
    o += rect(0, 26, 320, 146, "#090a0c")
    o += text(12, 50, f"M7 DIAG  P:{p_cnt}  {status}", 21, 6, LCD_AMB)
    o += text(12, 79, f"1-5: {b15}", 18, 4, LCD_WHT)
    o += text(12, 105, f"6-A: {b6a}", 18, 4, LCD_WHT)
    o += text(12, 133, f"B4:{b4} ISO:{iso} RX:{rx}", 18, 4, LCD_GRN)
    o += text(12, 160, f"PS:{ps}  PL:{pl}  LAST:{last}", 18, 4, LCD_GRY)
    return o


def lcd_upgrade():
    o = rect(0, 0, 320, 172, LCD_BG)
    o += rect(74, 58, 172, 56, "#161a1f", 10, "#4c545e", 1.8)
    o += text(160, 95, "Upgrade", 30, 6, "#ffffff", "m")
    return o


def lcd_stock_menu_panel():
    """Faithful reproduction of Godox's stock icon-only pull-down panel (m7_diag_menu.png):
    4 borderless dark tiles + thin right scrollbar; top-left = radio antenna icon,
    top-right = 3-line bulleted list icon, bottom-left = dim grey bolt+H (HSS),
    bottom-right = bold white TTL.
    """
    o = rect(0, 0, 320, 172, "#000000")
    # 4 borderless dark grey tiles
    tiles = [(10, 8), (165, 8), (10, 90), (165, 90)]
    for tx, ty in tiles:
        o += rect(tx, ty, 145, 74, "#151618", 8)
    # Right-edge vertical scrollbar indicator (shows 2 more tiles exist above)
    o += rect(315, 72, 4, 88, "#d0d4d8", 2)

    # Tile 1 (top-left): white Radio / Wireless antenna icon ((o))
    cx, cy = 82, 38
    o += f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="#ffffff"/>'
    o += line(cx, cy + 4, cx, cy + 25, "#ffffff", 3.6, 'stroke-linecap="round"')
    # Concentric wireless arcs left & right
    o += (
        '<g fill="none" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round">'
        f'<path d="M{cx - 9} {cy - 9}A13 13 0 0 0 {cx - 9} {cy + 9}"/>'
        f'<path d="M{cx + 9} {cy - 9}A13 13 0 0 1 {cx + 9} {cy + 9}"/>'
        f'<path d="M{cx - 16} {cy - 15}A22 22 0 0 0 {cx - 16} {cy + 15}"/>'
        f'<path d="M{cx + 16} {cy - 15}A22 22 0 0 1 {cx + 16} {cy + 15}"/>'
        '</g>'
    )

    # Tile 2 (top-right): white 3-line bulleted Settings menu icon
    mx = 219
    for i in range(3):
        my = 29 + i * 16
        o += f'<circle cx="{mx}" cy="{my}" r="3.4" fill="#ffffff"/>'
        o += line(mx + 12, my, mx + 39, my, "#ffffff", 4.2, 'stroke-linecap="round"')

    # Tile 3 (bottom-left): dim grey HSS lightning bolt + H
    o += '<path d="M79 102L62 128H74L68 150L92 121H79Z" fill="#6b7075"/>'
    o += text(89, 148, "H", 23, 6, "#6b7075")

    # Tile 4 (bottom-right): bold white TTL
    o += text(237, 142, "TTL", 40, 6, "#ffffff", "m")
    return o


# ==============================================================================
# DIAGRAM 1: Step 1 — Upgrade Mode & Stock MENU Panel Check
# ==============================================================================
def make_upgrade_diagram():
    W, H = 980, 420
    o = rect(0, 0, W, H, PAPER, 14, RULE, 1.2)
    o += text(28, 42, "STEP 1: ENTER UPGRADE MODE & VERIFY SETTINGS", 22, 6, INK)
    o += line(28, 56, W - 28, 56, RULE, 1.2)

    # Vertical divider between left (1A) and right (1B) panels
    o += line(520, 74, 520, H - 24, RULE, 1.2, 'stroke-dasharray="4 4"')

    # ---- Left panel: Enter Upgrade mode ----
    o += text(28, 84, "A. Put iT30Pro L into Upgrade mode", 18, 6, INK)
    o += flash_rear(126, 120, 4.0, lcd_upgrade(), highlight="menu", usb_plug=True, power_lit=False)

    # Callout 1: Switch OFF (bottom right button -> below right)
    o += poly([(372, 237), (408, 237), (408, 286)], ACCENT, 1.5)
    o += badge(408, 298, 1)
    o += text(426, 296, "Switch OFF", 15, 6, INK)
    o += text(426, 314, "hold power key", 13.5, 4, SOFT)

    # Callout 2: Hold MENU (middle right button -> upper right)
    o += poly([(372, 202), (408, 202), (408, 142)], ACCENT, 1.5)
    o += badge(408, 130, 2)
    o += text(426, 128, "Hold MENU", 15, 6, INK)
    o += text(426, 146, "keep holding", 13.5, 4, SOFT)

    # Callout 3: Plug USB-C (left side -> well below flash & foot)
    o += poly([(86, 190), (86, 326)], ACCENT, 1.5)
    o += badge(86, 338, 3)
    o += text(106, 336, "Plug data USB-C cable", 15, 6, INK)
    o += text(106, 354, "until screen shows Upgrade", 13.5, 4, SOFT)

    # ---- Right panel: Stock icon-only MENU panel check ----
    o += text(548, 84, "B. After flashing: confirm TTL & Wireless OFF", 18, 6, INK)
    o += text(548, 106, "Touch is disabled on M7 DIAG — press physical MENU button:", 14, 4, SOFT)

    # Compact stock menu screen card (accurate borderless icon tiles)
    o += rect(552, 162, 344, 194, "#0d0e10", 14, LINE_DK, 2.0)
    o += f'<g transform="translate(564 173)">{lcd_stock_menu_panel()}</g>'

    # Callout 1 ABOVE Radio tile (single clean leader line on top of card)
    o += badge(612, 134, 1)
    o += text(630, 132, "Radio icon (keep Wireless OFF)", 14.5, 6, INK)
    o += text(630, 149, "Swipe panel down for role if needed", 12.5, 4, SOFT)
    o += line(612, 146, 612, 192, ACCENT, 1.5)
    o += f'<circle cx="612" cy="192" r="2.8" fill="{ACCENT}"/>'

    # Callout 2 BELOW TTL tile
    o += line(801, 326, 801, 372, ACCENT, 1.5)
    o += f'<circle cx="801" cy="326" r="2.8" fill="{ACCENT}"/>'
    o += badge(801, 384, 2)
    o += text(819, 389, "Tap until TTL", 15, 6, INK)

    # Footer note on left
    o += text(28, 396, "To revert to stock anytime: repeat A and flash firmware/stock/iT30ProL_V1.01.bin.", 13.5, 4, SOFT)

    save_svg(
        "m7-diag-upgrade",
        W,
        H,
        o,
        "Camera manual style diagram showing how to enter Upgrade mode on the Godox iT30Pro L by holding MENU while plugging in USB-C, and Godox's stock icon-only MENU panel to confirm TTL mode and Wireless OFF",
    )


# ==============================================================================
# DIAGRAM 2: Diagnostic Screen Reference (WAIT vs. Active on Leica M7)
# ==============================================================================
def make_screens_diagram():
    W, H = 1020, 412
    o = rect(0, 0, W, H, PAPER, 14, RULE, 1.2)
    o += text(28, 42, "WHAT THE FLASH SCREEN SHOWS (M7 DIAG MODE)", 22, 6, INK)
    o += line(28, 56, W - 28, 56, RULE, 1.2)

    # ---- Left: Idle / WAIT screen ----
    o += text(28, 86, "1. Powered on (off camera / waiting)", 17, 6, INK)
    o += rect(28, 102, 344, 196, "#121417", 14, LINE_DK, 2.0)
    o += f'<g transform="translate(40 114)">{lcd_diag()}</g>'
    o += text(28, 322, "TTL in top-left confirms safe stock 26 \u00b5s pop mode.", 14, 4, SOFT)
    o += text(28, 342, "M / Multi modes hide this card so power stays visible.", 14, 4, SOFT)

    # Arrow between left and right
    o += line(382, 200, 410, 200, ACCENT, 2.2)
    o += arrow_head(416, 200, "r", ACCENT, 7)

    # ---- Right: Active screen on M7 + 5 manual callouts ----
    sx, sy = 426, 102
    o += text(sx, 86, "2. Mounted on Leica M7, after half-press (example)", 17, 6, INK)
    o += rect(sx, sy, 344, 196, "#121417", 14, LINE_DK, 2.0)
    o += (
        f'<g transform="translate({sx + 12} {sy + 12})">'
        + lcd_diag(
            p_cnt=12,
            status="OK",
            b15="00 20 00 15 00",
            b6a="00 00 DA 80 11",
            b4="15",
            iso="20/400",
            rx=10,
            ps=22,
            pl=34,
            last=80,
        )
        + "</g>"
    )

    # 5 aligned right-hand technical leader lines with subtle inner horizontal guides
    callouts = [
        (sy + 12 + 43, sx + 12 + 206, 1, "Pulse count & status", "P ticks up; OK if B4 != 00"),
        (sy + 12 + 72, sx + 12 + 178, 2, "Camera bytes 1-5", "raw hex from M7"),
        (sy + 12 + 98, sx + 12 + 186, 3, "Camera bytes 6-10", "shutter, meter, flags"),
        (sy + 12 + 126, sx + 12 + 224, 4, "B4, ISO, max RX", "ID+mode, hex/ISO & length"),
        (sy + 12 + 153, sx + 12 + 206, 5, "CLOCK pulse widths", "short, long, last (~4.5 \u00b5s)"),
    ]
    label_ys = [122, 164, 206, 248, 290]
    for (src_y, text_end_x, num, heading, sub), dst_y in zip(callouts, label_ys):
        x_edge = sx + 344
        # Subtle dotted guide inside black screen from text end to bezel edge
        o += line(text_end_x, src_y, x_edge - 8, src_y, "#4c535a", 1.0, 'stroke-dasharray="2 3"')
        o += poly([(x_edge - 8, src_y), (x_edge + 12, src_y), (x_edge + 22, dst_y), (x_edge + 34, dst_y)], ACCENT, 1.3)
        o += f'<circle cx="{x_edge - 8:g}" cy="{src_y:g}" r="2.6" fill="{ACCENT}"/>'
        o += badge(x_edge + 46, dst_y, num, r=10)
        o += text(x_edge + 62, dst_y - 1, heading, 14, 6, INK)
        o += text(x_edge + 62, dst_y + 15, sub, 12.5, 4, SOFT)

    # Footnote bar
    o += line(28, 366, W - 28, 366, RULE, 1.0)
    o += text(
        28,
        392,
        "Note: Screen 2 shows placeholder example values. Your M7's actual B4, ISO, and PS/PL counts are what we are capturing.",
        14,
        4,
        SOFT,
    )

    save_svg(
        "m7-diag-screens",
        W,
        H,
        o,
        "Side-by-side comparison of the M7 diagnostic flash screen when idle (WAIT) versus active on a Leica M7 (OK) with numbered callouts explaining every line",
    )


# ==============================================================================
# DIAGRAM 3: Step 2 — Leica M7 + iT30Pro L Mounting & Half-Press Plate (2x PNG)
# ==============================================================================
def make_camera_diagram():
    """Compose the Leica M7 pen-and-ink technical illustration (docs/img/m7-camera-art.jpg)
    with a crisp 2x vector overlay (exact M7 DIAG LCD, Leica-red numbered callouts, and
    the 4 right-hand workflow step cards) into docs/img/m7-diag-camera.png (1960 x 940).
    """
    W, H, S = 980, 470, 2                                       # logical 980x470 -> crisp 2x 1960x940 PNG
    magick = shutil.which("magick")
    if not magick:
        sys.exit("missing ImageMagick 7 ('magick') on PATH; install with: brew install imagemagick")
    art_path = os.path.join(OUT, "m7-camera-art.jpg")
    with Image.open(art_path) as raw_art:
        art = raw_art.convert("RGBA")

    # Crop tight around camera + flash in source art (1152 x 864)
    crop_x0, crop_y0, crop_x1, crop_y1 = 160, 75, 990, 795
    cropped = art.crop((crop_x0, crop_y0, crop_x1, crop_y1))

    # Match the outer art background (#f3f4f6) seamlessly to PAPER (#f4f5f6) on the left half
    # Place cropped art (830 x 720) into left area: target height ~382 logical px -> 764 px at 2x
    target_h = 382 * S
    scale = target_h / cropped.height
    target_w = round(cropped.width * scale)
    placed = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Logical placement origin (top-left of cropped art in 980x470 logical space)
    ax, ay = 34.0, 72.0

    # Helper: convert original 1152x864 art pixel coords -> 980x470 logical SVG coords
    ls = (target_h / S) / cropped.height                        # logical px per source art px
    def pt(ox, oy):
        return ax + (ox - crop_x0) * ls, ay + (oy - crop_y0) * ls

    # 1. Build base sheet PNG (#f4f5f6 rounded card) + pasted M7 illustration
    base_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * S}" height="{H * S}">'
        + rect(0, 0, W, H, PAPER, 14, RULE, 1.2)
        + text(28, 42, "STEP 2: MOUNT ON LEICA M7 & HALF-PRESS TO READ", 22, 6, INK)
        + line(28, 56, W - 28, 56, RULE, 1.2)
        + "</svg>"
    )

    # 2. Build transparent vector overlay: exact M7 DIAG LCD + callouts 1-4 + 4 right-hand step cards
    ov = ""

    # Exact dark LCD glass rectangle inside flash bezel (source x=383..569, y=151..259)
    lx0, ly0 = pt(383, 151)
    lx1, ly1 = pt(569, 259)
    lw, lh = lx1 - lx0, ly1 - ly0
    ov += rect(lx0, ly0, lw, lh, LCD_BG, 2.5)
    # Fit 320x172 firmware LCD cleanly inside (lw x lh) preserving true 320:172 aspect ratio
    lcd_s = min((lw - 4) / 320.0, (lh - 4) / 172.0)
    lcd_x = lx0 + (lw - 320.0 * lcd_s) / 2.0
    lcd_y = ly0 + (lh - 172.0 * lcd_s) / 2.0
    ov += (
        f'<g transform="translate({lcd_x:.2f} {lcd_y:.2f}) scale({lcd_s:.5f})">'
        + lcd_diag(
            p_cnt=12,
            status="OK",
            b15="00 20 00 15 00",
            b6a="00 00 DA 80 11",
            b4="15",
            iso="20/400",
            rx=10,
            ps=22,
            pl=34,
            last=80,
        )
        + "</g>"
    )

    # Callout 1: Left of Godox iT30Pro L body (source 332, 210)
    x1, y1 = pt(332, 210)
    ov += line(x1 - 24, y1, x1 - 2, y1, ACCENT, 1.6)
    ov += f'<circle cx="{x1 - 2:.1f}" cy="{y1:.1f}" r="3.0" fill="{ACCENT}"/>'
    ov += badge(x1 - 36, y1, 1, r=12)

    # Callout 2: M7 knurled shutter speed dial (source 724, 336) -> clear of flash body & badge 4
    x2, y2 = pt(724, 336)
    ov += line(x2, y2 - 24, x2, y2 - 2, ACCENT, 1.6)
    ov += f'<circle cx="{x2:.1f}" cy="{y2 - 2:.1f}" r="3.0" fill="{ACCENT}"/>'
    ov += badge(x2, y2 - 36, 2, r=12)

    # Callout 3: Rear ISO / DX dial right rim (source 682, 618) -> clean stub right
    x3, y3 = pt(682, 618)
    ov += line(x3 + 2, y3, x3 + 26, y3, ACCENT, 1.6)
    ov += f'<circle cx="{x3 + 2:.1f}" cy="{y3:.1f}" r="3.0" fill="{ACCENT}"/>'
    ov += badge(x3 + 38, y3, 3, r=12)

    # Callout 4: Half-press arrow over M7 shutter release & ON/OFF collar (source 812, 330)
    x4, y4 = pt(812, 330)
    ov += line(x4, y4 - 36, x4, y4 - 11, ACCENT, 2.2)
    ov += arrow_head(x4, y4 - 6, "d", ACCENT, 6.5)
    ov += badge(x4, y4 - 50, 4, r=12)

    # Right-hand 4 numbered workflow cards (vertically balanced inside 78 px cards)
    rx = 524
    steps = [
        (1, "Mount flash OFF, then turn ON",
         "Slide firmly into M7 hot shoe. Turn flash on,",
         "unlock, and confirm green TTL top-left."),
        (2, "Set M7 shutter dial for each test",
         "Test 1/50 (flash), 1/125, AUTO, and",
         "optionally B or 1/60 (plus 1/30)."),
        (3, "Change ISO / DX dial (comp ring at 0)",
         "Record at ISO 400 and ISO 100 (or DX",
         "only if a DX-coded roll is loaded)."),
        (4, "M7 ON (red dot hidden) \u2192 half-press ~1 s",
         "Rotate collar ON to cover red OFF dot,",
         "half-press without firing, then snap photo."),
    ]
    ys = [108, 198, 288, 378]
    for (num, title, l1, l2), y0 in zip(steps, ys):
        ov += rect(rx, y0 - 24, 428, 78, CARD, 8, RULE, 1.2)
        ov += badge(rx + 24, y0 - 2, num, r=12)
        ov += text(rx + 46, y0 + 2, title, 16, 6, INK)
        ov += text(rx + 46, y0 + 22, l1, 13.5, 4, SOFT)
        ov += text(rx + 46, y0 + 40, l2, 13.5, 4, SOFT)

    ov_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * S}" height="{H * S}">'
        + ov
        + "</svg>"
    )

    with tempfile.TemporaryDirectory() as d:
        b_svg, b_png = os.path.join(d, "base.svg"), os.path.join(d, "base.png")
        o_svg, o_png = os.path.join(d, "ov.svg"), os.path.join(d, "ov.png")
        with open(b_svg, "w", encoding="utf8") as f:
            f.write(base_svg)
        with open(o_svg, "w", encoding="utf8") as f:
            f.write(ov_svg)
        subprocess.run([magick, "-background", "none", b_svg, b_png], check=True)
        subprocess.run([magick, "-background", "none", o_svg, o_png], check=True)

        with Image.open(b_png) as b_im, Image.open(o_png) as o_im:
            canvas = b_im.convert("RGBA")
            overlay = o_im.convert("RGBA")

        # Flood-fill exterior near-white background from edges so interior chrome highlights stay untouched
        px_art = placed.load()
        pw, ph = placed.size
        pr, pg, pb = 0xF4, 0xF5, 0xF6
        def is_bg(r, g, b):
            return r > 228 and g > 228 and b > 228 and max(r, g, b) - min(r, g, b) < 12
        seen = bytearray(pw * ph)
        stack = []
        def push(xx, yy):
            idx = yy * pw + xx
            if not seen[idx]:
                r, g, b, _ = px_art[xx, yy]
                if is_bg(r, g, b):
                    seen[idx] = 1
                    stack.append((xx, yy))
        for xx in range(pw):
            push(xx, 0)
            push(xx, ph - 1)
        for yy in range(ph):
            push(0, yy)
            push(pw - 1, yy)
        while stack:
            xx, yy = stack.pop()
            px_art[xx, yy] = (pr, pg, pb, 0)
            if xx > 0: push(xx - 1, yy)
            if xx + 1 < pw: push(xx + 1, yy)
            if yy > 0: push(xx, yy - 1)
            if yy + 1 < ph: push(xx, yy + 1)
        canvas.alpha_composite(placed, (round(ax * S), round(ay * S)))
        canvas.alpha_composite(overlay)

        out_path = os.path.join(OUT, "m7-diag-camera.png")
        canvas.save(out_path, optimize=True)
        print(f"wrote {out_path} ({os.path.getsize(out_path) // 1024} KB)")


if __name__ == "__main__":
    make_upgrade_diagram()
    make_screens_diagram()
    make_camera_diagram()
