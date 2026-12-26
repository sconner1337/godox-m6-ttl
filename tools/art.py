#!/usr/bin/env python3
"""Draws the repository's pictures as SVG: python tools/art.py  -> docs/img/*.svg   (pip install fonttools)
The screens follow src/shared/look.c: same places, sizes, colours and arithmetic. Letters are Blinker (OFL), turned into outlines."""
import os
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, "docs", "img")
FACE = {w: TTFont(os.path.join(ROOT, "src", "shared", "font", f"Blinker-{n}.ttf")) for w, n in ((4, "Regular"), (6, "SemiBold"))}
WHITE, GREY, DIM, RED, BAR, LINE = "#fff", "#a3a6b0", "#5a5c69", "#ff3a2a", "#212830", "#52586a"
WALL, PAPER, INK, SOFT = "#434d54", "#f3f5f4", "#15181a", "#5c656b"
NOTE = ("The last flash that could do this on a Leica M6 TTL", "came out in 2009. Now a Godox iT30Pro can do it too.")
WIRE = {"X": "#d92d20", "CLOCK": "#23833b", "DATA": "#1f6feb", "LIGHT": "#d98a00"}

def width(s, size, weight=6): f = FACE[weight]; m = f.getBestCmap(); return sum(f.getGlyphSet()[m[ord(c)]].width for c in s) * size / f["head"].unitsPerEm
def text(x, y, s, size, weight=6, fill=WHITE, at="l"):
    f = FACE[weight]; k = size / f["head"].unitsPerEm; m = f.getBestCmap(); g = f.getGlyphSet(); names = [m.get(ord(c), ".notdef") for c in s]; w = sum(g[n].width for n in names) * k
    x -= {"l": 0, "m": w / 2, "r": w}[at]; d = []
    for n in names: p = SVGPathPen(g, lambda v: f"{v:.1f}".rstrip("0").rstrip(".")); g[n].draw(TransformPen(p, (k, 0, 0, -k, x, y))); d.append(p.getCommands()); x += g[n].width * k
    return f'<path fill="{fill}" d="{"".join(d)}"/>'
def rect(x, y, w, h, fill, r=0, extra=""): return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"' + (f' rx="{r:g}"' if r else "") + f" {extra}/>"
def svg(name, w, h, body, label, style=""):
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">' + (f"<style>{style}</style>" if style else "") + body + "</svg>\n"
    open(os.path.join(OUT, name + ".svg"), "w", encoding="utf8", newline="\n").write(s); print(f"{name}.svg {len(s) // 1024} KB")

# ---- the flash's screen, 320 x 172
def metres(v): return f"{v:.1f}" if v < 9.95 else str(round(v))
def scale(n, x, lo, hi):
    o = "".join(rect(70 + i * 180 / n - (1 if i % 3 == 0 else .7), 76 if i % 3 == 0 else 79, 2 if i % 3 == 0 else 1.4, 10 if i % 3 == 0 else 7, GREY, extra="" if i % 3 == 0 else 'opacity=".56"') for i in range(n + 1))
    return o + text(62, 87, lo, 14, 4, GREY, "r") + text(258, 87, hi, 14, 4, GREY) + rect(68 + x, 73, 4, 15, RED)
def columns(cells, y0=133):
    n = len(cells); o = ""
    for i, (v, unit, name) in enumerate(cells):
        x = 10 + 300 / n * (i + .5); w, u = width(v, 30), width(unit, 16, 4) + 2 if unit else 0; o += text(x - (w + u) / 2, y0, v, 30) + (text(x - (w + u) / 2 + w + 2, y0, unit, 16, 4, GREY) if unit else "") + text(x, 154, name, 16, 6, GREY, "m")
        if i: o += rect(10 + 300 / n * i, 112, 1, 42, LINE)
    return o
GUIDE = 10.5                                                            # as in src/build.py
def reach(iso, stops): return [(metres(GUIDE * (iso / 100) ** .5 * 2 ** (-stops / 2) / f), "m", f"F{f}") for f in (2, 4, 8, 16)]
def screen(mode, comp=0, power=0, iso=400):
    title = text(12, 21, mode, 22, 6, RED if mode == "M6" else WHITE); battery = rect(279, 6, 26, 16, "none", 4, f'stroke="{WHITE}" stroke-width="1.6"') + "".join(rect(283 + 7 * i, 9.5, 5, 9, WHITE, 1) for i in range(3)) + rect(306.5, 11, 2, 6, WHITE, 1)
    o = title + battery + (text(270, 21, f"ISO {iso}", 18, 6, WHITE, "r") if mode in ("M6", "M") else "") + rect(10, 102, 300, 62, BAR, 8)
    if mode in ("M6", "TTL"):
        n = "0" if not comp else f"{'+' if comp > 0 else chr(0x2212)}{abs(comp) // 3}.{'037'[abs(comp) % 3]}"; o += text(160, 67, n, 50, 6, WHITE, "m") + scale(18, 90 + 10 * comp, "\u22123", "+3")
    if mode in ("M", "Multi"): o += text(160, 67, f"1/{2 ** power}", 50, 6, WHITE, "m") + scale(21, (21 - 3 * power) * 180 / 21, "1/128", "1/1")
    if mode == "M6": o += columns(reach(iso, comp / 3))
    if mode == "M": o += columns(reach(iso, power))
    if mode == "Multi": o += columns([("5", "", "TIMES"), ("5", "", "HZ")])
    if mode == "CLE": o += text(160, 82, "TTL", 50, 6, WHITE, "m") + text(160, 139, "Camera dial at A", 20, 4, GREY, "m")
    if mode == "TTL": o += rect(41, 124, 231, 2, GREY, extra='opacity=".56"') + "".join(rect(40 + 57.5 * i, 119, 2, 7, GREY) + text(41 + 57.5 * i, 145, t, 17, 6, GREY, "m") for i, t in enumerate(("0.5", "1", "2", "4", "9"))) + text(292, 145, "m", 17, 4, GREY, "m")
    return o
def flash(x, y, mm, inner):                                             # an iT30Pro from behind, drawn in millimetres: 65 wide, screen left, SET, MENU and the green power/flash key right, wheel on top, quick-release foot below
    defs = ('<linearGradient id="body" x2="0" y2="1"><stop offset="0" stop-color="#54585b"/><stop offset=".13" stop-color="#3b3f42"/><stop offset=".16" stop-color="#25282a"/><stop offset="1" stop-color="#1a1c1e"/></linearGradient>'
            '<linearGradient id="knob" x2="1"><stop offset="0" stop-color="#101112"/><stop offset=".3" stop-color="#4a4e51"/><stop offset=".55" stop-color="#2b2e30"/><stop offset="1" stop-color="#0c0d0e"/></linearGradient>')
    ribs = "".join(rect(38.2 + i * .75, -3.7, .3, 3.5, "#000", extra='opacity=".45"') for i in range(28))
    key = lambda y, c: rect(54.6, y, 6.6, 4.3, "#0b0c0d", 1.5) + rect(55, y + .35, 5.8, 3.5, c, 1.2)
    o = rect(22, 38, 21, 3.4, "#0f1011", .6) + rect(20, 40.6, 25, 3.2, "#26292b", .8) + rect(23, 43.6, 19, 1.6, "#8f979b", .4)          # foot
    o += rect(41, -.6, 15, 1.2, "#0b0c0d") + rect(38, -3.8, 21.4, 3.6, "url(#knob)", .9) + ribs                                             # wheel
    o += '<path d="M5.2 0H59.8Q61.6 0 62.4 1.6L64.6 6.4Q65 7.2 65 8.2V34Q65 38 61 38H4Q0 38 0 34V8.2Q0 7.2 .4 6.4L2.6 1.6Q3.4 0 5.2 0Z" fill="url(#body)"/>' + '<path d="M.6 6.2H64.4" stroke="#0d0e0f" stroke-width=".25"/>'
    o += rect(3.4, 8.6, 48.6, 27, "#060707", 2.2) + f'<g transform="translate(5 9.9) scale(.1425)">{inner}</g>'                             # glass and screen
    o += key(10, "#2c3032") + key(18.4, "#2c3032") + key(27.2, "#3fbf6b") + text(57.9, 16.6, "SET", 1.9, 6, "#aab1b5", "m") + text(57.9, 25, "MENU", 1.9, 6, "#aab1b5", "m") + '<g stroke="#aab1b5" stroke-width=".28" fill="none"><path d="M55.9 32.4A.85.85 0 1 0 57 32.4M56.45 31.9V33"/><path d="M57.6 33.9L58.4 32"/></g><path d="M60 31.8L58.9 33.2H59.6L59.2 34.3L60.5 32.8H59.8Z" fill="#aab1b5"/>'
    return f"<defs>{defs}</defs>" + f'<g transform="translate({x} {y}) scale({mm})">{o}</g>'

def banner():
    T = 7; css = "".join(f".s{i}{{opacity:{1 if i == 3 else 0};animation:s{i} {T}s step-end 3}}@keyframes s{i}{{" + "".join(f"{q}%{{opacity:{1 if j == i else 0}}}" for j, q in enumerate((0, 16, 24, 32))) + "}" for i in range(4))
    css += f".lit{{opacity:0;animation:lit {T}s linear 3}}@keyframes lit{{0%,49.6%{{opacity:0}}50%{{opacity:1}}53%{{opacity:.8}}70%,100%{{opacity:0}}}}"      # the flash: one every seven seconds, three times
    css += f".word{{opacity:1;animation:word {T}s linear 3}}@keyframes word{{0%,49.6%{{opacity:0}}50%,82%{{opacity:1}}97%,100%{{opacity:0}}}}.word.last{{animation:none;animation:last {3 * T}s linear 1}}@keyframes last{{0%,83.2%{{opacity:0}}83.4%,100%{{opacity:1}}}}"
    css += "@media (prefers-reduced-motion:reduce){.s0,.s1,.s2,.s3,.lit,.word,.word.last{animation:none}}"
    defs = ('<defs><radialGradient id="dim" cx=".76" cy=".34" r=".9"><stop offset="0" stop-color="#4a545a"/><stop offset=".5" stop-color="#343c41"/><stop offset="1" stop-color="#1f2427"/></radialGradient>'
            '<radialGradient id="hot" cx=".76" cy=".4" r=".85"><stop offset="0" stop-color="#fff"/><stop offset=".3" stop-color="#fffaf0" stop-opacity=".95"/><stop offset=".7" stop-color="#e4eaec" stop-opacity=".5"/><stop offset="1" stop-color="#cfd8db" stop-opacity=".12"/></radialGradient>'
            '<filter id="glow" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="13"/></filter></defs>')
    words = lambda c: text(58, 178, "FILM", 164, 6, c) + text(58, 322, "TTL", 164, 6, c)
    lit = f'<g filter="url(#glow)" opacity=".75">{words("#fff3cf")}</g>{words("#fffdf6")}'
    note = text(62, 384, NOTE[0], 27, 4, "#eef2f3") + text(62, 420, NOTE[1], 27, 4, "#eef2f3")
    shade = rect(0, 344, 760, 136, "#1f2427", extra='opacity=".0"')
    svg("banner", 1280, 480, defs + rect(0, 0, 1280, 480, "url(#dim)", 20) + f'<g class="lit">{rect(0, 0, 1280, 480, "url(#hot)", 20)}</g>' + words("#66727a") + f'<g class="word">{lit}</g><g class="word last">{lit}</g>' + note + flash(716, 104, 7.7, "".join(f'<g class="s{i}">{screen("M6", i)}</g>' for i in range(4))),
        "Film TTL. " + " ".join(NOTE) + " Picture: a Godox iT30Pro from behind, in M6 mode, lighting up the words.", css)

def screens():
    for n, a, what in (("m6", dict(mode="M6"), "M6 mode: compensation 0, ISO 400, reach at f/2, f/4, f/8 and f/16"), ("cle", dict(mode="CLE"), "CLE mode: camera dial at A"), ("m", dict(mode="M", power=3), "M mode: power 1/8 and the right distance at each aperture")):
        svg("screen-" + n, 352, 204, rect(0, 0, 352, 204, "#000", 20) + f'<g transform="translate(16 16)">{screen(**a)}</g>', what)

# ---- diagrams
def sheet(w, h): return rect(0, 0, w, h, PAPER, 14)
def poly(points, c, w=3): return f'<path fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" d="M' + "L".join(f"{x:g} {y:g}" for x, y in points) + '"/>'
def cycle():
    W = 1000; o = sheet(W, 330) + text(32, 46, "One round of communication, every 314 ms", 26, 6, INK); hi, lo = 100, 140; p = [(130, lo)]
    def pulse(x, w): p.extend([(x, lo), (x, hi), (x + w, hi), (x + w, lo)])
    def clocks(x, n):
        for i in range(n): p.extend([(x + i * 10, lo), (x + i * 10, hi + 12), (x + i * 10 + 5, hi + 12), (x + i * 10 + 5, lo)])
    pulse(150, 48); clocks(226, 16); pulse(560, 30); clocks(618, 10); p.append((968, lo)); o += text(32, 128, "CLOCK", 20, 6, WIRE["CLOCK"]) + poly(p, WIRE["CLOCK"])
    o += text(32, 208, "DATA", 20, 6, WIRE["DATA"]) + poly([(130, 184), (226, 184)], WIRE["DATA"]) + rect(226, 184, 156, 34, WIRE["DATA"], 6) + text(304, 207, "10 bytes", 19, 6, WHITE, "m") + poly([(382, 184), (618, 184)], WIRE["DATA"]) + rect(618, 184, 96, 34, "#8a4fd0", 6) + text(666, 207, "6 bytes", 19, 6, WHITE, "m") + poly([(714, 184), (968, 184)], WIRE["DATA"])
    for x, a, b in ((174, "160 \u00b5s", "\u201cI send\u201d"), (575, "100 \u00b5s", "\u201cyou answer\u201d")): o += text(x, 88, a, 18, 6, INK, "m") + text(x, 168, b, 18, 4, SOFT, "m")
    for x, t in ((304, "camera to flash"), (666, "flash to camera"), (471, "56 ms pause"), (840, "248 ms pause")): o += text(x, 250, t, 19, 4, SOFT, "m")
    svg("round", W, 330, o + text(32, 300, "Not to scale. Each bit is one clock: 18 \u00b5s high, 18 \u00b5s low, lowest bit first.", 18, 4, SOFT), "The camera's clock and data lines during one round of communication")
def shot():
    W = 1000; X0, K = 150, 2700; at = lambda ms: X0 + ms * K; o = sheet(W, 400) + text(32, 46, "One shot: f/16, ISO 400, wall at 1.5 m", 26, 6, INK)
    for i in range(7): o += rect(at(i * .05), 80, 1, 262, "#d5dadb") + text(at(i * .05), 366, f"{i * .05:.2f}", 17, 4, SOFT, "m")
    o += text(120, 366, "ms", 17, 4, SOFT, "r")
    o += text(32, 128, "X", 20, 6, WIRE["X"]) + poly([(120, 100), (at(0), 100), (at(0), 140), (970, 140)], WIRE["X"]) + text(at(0) + 14, 128, "shutter open: fire", 18, 4, INK)
    o += text(32, 218, "LIGHT", 20, 6, WIRE["LIGHT"]) + f'<path fill="{WIRE["LIGHT"]}" d="M{at(.088):g} 230C{at(.096):g} 180 {at(.105):g} 176 {at(.12):g} 175L{at(.248):g} 175C{at(.254):g} 180 {at(.258):g} 224 {at(.275):g} 230Z"/>' + text(at(.168), 209, "tube burns", 18, 6, WHITE, "m")
    o += text(32, 308, "CLOCK", 20, 6, WIRE["CLOCK"]) + poly([(120, 320), (at(.245), 320), (at(.245), 272), (970, 272)], WIRE["CLOCK"]) + text(at(.245) - 14, 296, "enough light on the film: stop", 18, 4, INK, "r")
    svg("shot", W, 400, o, "One shot over time: the shutter contact closes, the tube lights after about 0.09 ms, and the camera raises CLOCK at 0.245 ms to stop it")
if __name__ == "__main__": banner(); screens(); cycle(); shot()
