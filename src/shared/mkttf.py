"""Fonts for the flash's LVGL 8 out of Blinker (OFL, src/shared/font). A font = characters drawn from a TTF and small drawings (scales) as characters of their own.
make(at) -> (bytes to place at flash address `at`, C header text)."""
import os, struct
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); STOCK_FNS = (0x080382FD, 0x08038211)      # get_glyph_dsc, get_glyph_bitmap: the same in every stock font
FACE = {4: "Blinker-Regular.ttf", 6: "Blinker-SemiBold.ttf"}; GREY = 163 / 255                # GREY: the design's #A3A6B0 against white
AZ = "abcdefghijklmnopqrstuvwxyz"
FONTS = {  # name: (size, weight, characters)
    "BIG": (50, 6, "0123456789+-./TL"), "MODE": (32, 6, "M67CLETulti"), "NUM": (30, 6, "0123456789."), "NAME": (22, 6, "M6CLETulti0123456789+-."),
    "ISO": (18, 6, "ISO 0123456789"), "BOLD": (16, 6, "F0123456789.TIMESHZm"), "TEXT": (16, 4, " +-/0123456789ACDHLMRSTWm" + AZ), "ENDS": (14, 4, "+-/0123456789"), "NOTE": (20, 4, " -ACHSTW" + AZ)}
def glyph(face, ch):
    ch = "\u2212" if ch == "-" else ch; adv = face.getlength(ch); im = Image.new("L", (120, 120)); ImageDraw.Draw(im).text((30, 80), ch, font=face, fill=255, anchor="ls"); b = im.getbbox()
    if not b: return round(adv * 16), 0, 0, 0, 0, []
    c = im.crop(b); return round(adv * 16), c.width, c.height, b[0] - 30, 80 - b[3], [(v * 15 + 127) // 255 for v in c.tobytes()]
def drawing(w, h, lines):                                              # lines: x, y0, x-width, y1, brightness 0..1; drawn 8 times finer
    k = 8; im = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(im)
    for x0, y0, x1, y1, v in lines: d.rectangle([round(x0 * k), round(y0 * k), round(x1 * k) - 1, round(y1 * k) - 1], fill=round(v * 255))
    return w * 16, w, h, 0, 0, [(v * 15 + 127) // 255 for v in im.resize((w, h), Image.BOX).tobytes()]
def ticks(n):                                                          # n thirds of a stop over 180 px, whole stops longer
    L = []
    for i in range(n + 1): x = 1 + i * 180 / n; big = i % 3 == 0; t = 1.0 if big else .7; L.append((x - t, 0 if big else 3, x + t, 10, 1 if big else .56))
    a, w, h, x, y, p = drawing(182, 10, L); return a, w, h, x, 18, p
def ruler():                                                           # Godox's TTL scale 0.5 1 2 4 9 (m) with its numbers; 0.5 m at pixel 11, 9 m at 241
    a, w, h, _, _, line = drawing(252, 28, [(11, 5, 242, 7, .56)] + [(10.5 + i * 57.5, 0, 12.5 + i * 57.5, 7, 1) for i in range(5)]); im = Image.new("L", (w, h)); d = ImageDraw.Draw(im); f = ImageFont.truetype(os.path.join(HERE, "font", FACE[6]), 17)
    for i, t in enumerate(("0.5", "1", "2", "4", "9")): d.text((11.5 + i * 57.5, 24), t, font=f, fill=255, anchor="ms")
    return a, w, h, 0, 0, [max(p, (v * 15 + 127) // 255) for p, v in zip(line, im.tobytes())]
def pack(at, line, base, glyphs):                                      # glyphs: {code: (adv, w, h, ox, oy, px)}
    codes = sorted(glyphs); a_dsc, a_map, a_list = 32, 56, 76; a_g = a_list + 2 * len(codes); a_g += -a_g % 4; a_b = a_g + 8 * (len(codes) + 1); bm, gd = bytearray(), bytearray(8)
    for c in codes:
        adv, w, h, ox, oy, px = glyphs[c]; assert w < 256 and h < 256 and adv < 4096 and -128 <= ox < 128 and -128 <= oy < 128; gd += struct.pack("<IBBbb", len(bm) | adv << 20, w, h, ox, oy); px = px + [0] * (len(px) % 2); bm += bytes(px[i] << 4 | px[i + 1] for i in range(0, len(px), 2))
    out = bytearray(a_b); struct.pack_into("<IIhhIIII", out, 0, *STOCK_FNS, line, base, 0x1FF00, at + a_dsc, 0, 0); struct.pack_into("<IIIIHHI", out, a_dsc, at + a_b, at + a_g, at + a_map, 0, 0, 0x0801, 0)
    struct.pack_into("<IHHIIHBB", out, a_map, codes[0], codes[-1] - codes[0] + 1, 1, at + a_list, 0, len(codes), 3, 0); struct.pack_into(f"<{len(codes)}H", out, a_list, *(c - codes[0] for c in codes)); out[a_g:a_b] = gd; out += bm; return bytes(out + bytes(-len(out) % 4))
def make(at):
    blob = bytearray(); H = []
    for name, (size, wt, chars) in FONTS.items():
        face = ImageFont.truetype(os.path.join(HERE, "font", FACE[wt]), size); g = {ord(c): glyph(face, c) for c in dict.fromkeys(chars)}; up = max(v[2] + v[4] for v in g.values()); dn = max(0, -min(v[4] for v in g.values()))
        if name == "NUM":                                              # the small grey m behind a distance
            m = glyph(ImageFont.truetype(os.path.join(HERE, "font", FACE[4]), 16), "m"); g[ord("m")] = (m[0] + 32, m[1], m[2], m[3] + 2, m[4], [round(v * GREY) for v in m[5]])
        H.append(f"#define F_{name} 0x{at + len(blob):08X}u\nenum {{ UP_{name} = {up} }};   /* baseline below the label's top */"); blob += pack(at + len(blob), up + dn, dn, g)
        if name in ("BIG", "NAME"): H.append(f"static const u8 ADV_{name}[] = {{ " + ", ".join(str(round(g[c][0] / 16) if c in g else 0) for c in range(43, 58)) + " };   /* '+' ... '9' */")
    H.append(f"#define F_DRAW 0x{at + len(blob):08X}u"); blob += pack(at + len(blob), 28, 0, {ord("e"): ticks(18), ord("p"): ticks(21), ord("r"): ruler()})
    return bytes(blob), "\n".join(H) + "\n"
if __name__ == "__main__": b, h = make(0x0809B540); print(len(b), "bytes"); print(h)
