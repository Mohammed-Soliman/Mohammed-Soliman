"""Builds every image in assets/. Run: python assets/source/build.py

Classic Alexandrian (Egyptian and Greek) style: tessera mosaics and black-figure
pottery. Needs numpy, scipy, pillow, fonttools, Google Chrome, and the Perpetua
Titling and Palatino fonts from Windows. All lettering becomes outlines.
"""
import base64
import io
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

from mosaic import mosaic, rgb, statue

OUT = Path(__file__).parent.parent
FONTS = Path("C:/Windows/Fonts")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
CAPS, BODY, ITALIC = "PERTIBD.TTF", "pala.ttf", "palai.ttf"
S = 2  # mosaic pixels per displayed pixel

UMBER, CREAM, RED, OCHRE, BLUE, SKY, TEAL, PLASTER = (
    "#2a1712", "#f0e0ba", "#a63d28", "#d59a35", "#1d4e78", "#5f9cb5", "#2f7672", "#ecdfc3")


# ---------- lettering ----------
@lru_cache(None)
def font(name):
    return TTFont(FONTS / name)


def text(s, x, y, size, fill=UMBER, face=CAPS, anchor="start", track=0.0, room=None, extra=""):
    f = font(face)
    cmap, glyphs, k = f.getBestCmap(), f.getGlyphSet(), size / f["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    width = sum(glyphs[g].width * k + track for g in names) - track
    assert room is None or width <= room, (s, width, room)
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for g in names:
        glyphs[g].draw(TransformPen(pen, Transform(k, 0, 0, -k, x, y)))
        x += glyphs[g].width * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


# ---------- drawing pieces ----------
def ink(d, fill="none", w=2.2, stroke=UMBER, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'


def waves(x0, x1, y, h, fill, unit):
    """The running-dog wave scroll."""
    count = max(1, round((x1 - x0) / unit))
    u = (x1 - x0) / count
    d = "M0 1C.36 1 .5 .72 .5 .42C.5 .1 .72 -.02 .86 .14C1 .3 .9 .56 .72 .5C.8 .46 .82 .32 .74 .3C.62 .28 .6 .5 .66 .68C.74 .92 .9 1 1 1Z"
    return "".join(f'<path transform="translate({x0+i*u:.2f} {y}) scale({u:.3f} {h})" d="{d}" fill="{fill}"/>' for i in range(count))


def frame(W, H, b, unit):
    """Dark edge, wave scroll on all four sides, red inner line."""
    out = [f'<path fill-rule="evenodd" fill="{CREAM}" d="M0 0H{W}V{H}H0ZM{b} {b}V{H-b}H{W-b}V{b}Z"/>',
           f'<rect x="2.500" y="2.500" width="{W-5}" height="{H-5}" fill="none" stroke="{UMBER}" stroke-width="5"/>']
    h, o = b - 13, 6
    out.append(f'<g transform="translate(0 {o+h}) scale(1 -1)">{waves(b, W-b, 0, h, BLUE, unit)}</g>')
    out.append(f'<g transform="translate(0 {H-o-h})">{waves(b, W-b, 0, h, BLUE, unit)}</g>')
    out.append(f'<g transform="translate({o+h} 0) rotate(90)">{waves(b, H-b, 0, h, BLUE, unit)}</g>')
    out.append(f'<g transform="translate({W-o-h} {H}) rotate(-90)">{waves(b, H-b, 0, h, BLUE, unit)}</g>')
    q = (o + b - 7) / 2 + 1
    for x in (q, W - q):
        for y in (q, H - q):
            out.append(f'<circle cx="{x}" cy="{y}" r="{h*.42}" fill="{RED}"/><circle cx="{x}" cy="{y}" r="{h*.16}" fill="{OCHRE}"/>')
    out.append(f'<rect x="{b-2.5}" y="{b-2.5}" width="{W-2*b+5}" height="{H-2*b+5}" fill="none" stroke="{RED}" stroke-width="5"/>')
    return "".join(out)


def small_frame(W, H, b):
    """Dentil border for the little panels."""
    out = f'<path fill-rule="evenodd" fill="{CREAM}" d="M0 0H{W}V{H}H0ZM{b} {b}V{H-b}H{W-b}V{b}Z"/>'
    h, y = b - 8, 4
    for along, turn in ((W, ""), (W, f"translate(0 {H}) scale(1 -1)"), (H, "matrix(0 1 1 0 0 0)"), (H, f"matrix(0 1 -1 0 {W} 0)")):
        count = round((along - 2 * y) / 9) | 1
        u = (along - 2 * y) / count
        out += f'<g transform="{turn}">' + "".join(f'<rect x="{y+i*u:.2f}" y="{y}" width="{u:.2f}" height="{h}" fill="{(BLUE, CREAM)[i % 2]}"/>' for i in range(count)) + "</g>"
    return (out + f'<rect x="1.500" y="1.500" width="{W-3}" height="{H-3}" fill="none" stroke="{UMBER}" stroke-width="4"/>'
            f'<rect x="{b-2}" y="{b-2}" width="{W-2*b+4}" height="{H-2*b+4}" fill="none" stroke="{RED}" stroke-width="4"/>')


def pharos(x, y, s):
    """The lighthouse: square, octagonal and round storeys, statue and fire on top. (x, y) is its foot."""
    lit, shade = "#f0dcae", "#c39a62"
    def storey(y0, y1, w0, w1):
        return (ink(f"M{-w0} {y0}L{-w1} {y1}H{w1}L{w0} {y0}Z", lit) + f'<path d="M{w0*.25} {y0}L{w1*.25} {y1}H{w1}L{w0} {y0}Z" fill="{shade}"/>'
                + ink(f"M{-w1-4} {y1}H{w1+4}V{y1-6}H{-w1-4}Z", OCHRE))
    out = ink("M-64 6C-60 -10 -46 -8 -38 -12H40C48 -8 60 -10 66 6Z", "#8a5a3a") + storey(-10, -104, 33, 25) + storey(-110, -158, 17, 14) + storey(-164, -190, 10, 8)
    out += ink("M-7 -10V-28C-7 -38 7 -38 7 -28V-10Z", UMBER, 1)
    for wy in (-52, -72, -90):
        out += "".join(f'<rect x="{wx}" y="{wy}" width="5" height="9" fill="{UMBER}"/>' for wx in (-15, -2.500, 10))
    out += "".join(f'<rect x="{wx}" y="-140" width="4" height="10" fill="{UMBER}"/>' for wx in (-8, 4))
    out += ink("M-9 -196C-15 -208 -5 -213 -5 -224C2 -219 1 -213 4 -210C6 -214 5 -218 5 -220C14 -212 14 -203 9 -196Z", "#e2622c", 1.6) + ink("M-4 -197C-6 -204 0 -206 0 -212C5 -206 5 -201 4 -197Z", "#ffd873", 0)
    return f'<g transform="translate({x} {y}) scale({s})">{out}</g>'


def ship(x, y, s):
    out = ink("M0 -14V-92", w=4) + ink("M-34 -86H34", w=3.5)
    out += ink("M-32 -84C-42 -62 -40 -44 -34 -28C-12 -20 12 -20 34 -28C42 -44 40 -62 32 -84Z", CREAM)
    out += "".join(f'<path d="M{a} -84C{a*1.28} -62 {a*1.25} -44 {a*1.06} -25" fill="none" stroke="{RED}" stroke-width="6"/>' for a in (-22, 0, 22))
    out += ink("M-64 -26C-54 -12 -40 -8 -30 -8H34C48 -10 58 -20 60 -42C68 -48 74 -42 70 -36C70 -8 54 12 34 12H-32C-52 12 -62 -4 -64 -26Z", "#7d3a22")
    out += ink("M-52 -4H56", w=2.5, stroke=OCHRE) + ink("M46 0a5 4 0 1 0 .1 0Z", CREAM, 1.5)
    out += "".join(ink(f"M{a} 4L{a-10} 24", w=2.5) for a in range(-34, 34, 13))
    return f'<g transform="translate({x} {y}) scale({s})">{out}</g>'


def dolphin(x, y, s, flip=1):
    out = ink("M-44 14C-34 -18 10 -30 34 -4C42 -4 50 0 54 6C44 8 38 8 32 10C16 14 0 4 -20 14C-26 18 -30 24 -30 34C-38 30 -40 26 -44 26C-52 28 -58 24 -62 18C-54 20 -48 18 -44 14Z", BLUE)
    out += ink("M-4 -18C-2 -30 8 -32 16 -32C12 -26 12 -22 14 -17", BLUE) + ink("M10 6C6 16 2 20 -6 22C-4 14 -2 10 0 5", BLUE) + ink("M-26 8C-10 -4 14 -4 30 8C14 12 0 2 -20 14Z", CREAM, 0)
    out += f'<circle cx="31" cy="-1" r="3" fill="{CREAM}"/>'
    return f'<g transform="translate({x} {y}) scale({s*flip} {s})">{out}</g>'


def lotus(x, y, s, h):
    out = ink(f"M0 0C-4 {h*.4} 4 {h*.7} 0 {h}", w=4, stroke="#3c6b45")
    out += ink("M0 2C-26 -4 -30 -28 -28 -40C-20 -34 -16 -30 -13 -24C-12 -38 -6 -48 0 -54C6 -48 12 -38 13 -24C16 -30 20 -34 28 -40C30 -28 26 -4 0 2Z", "#e9b7a0")
    out += ink("M0 1C-12 -8 -10 -36 0 -52C10 -36 12 -8 0 1Z", CREAM) + ink("M-15 -4C-6 4 6 4 15 -4", w=5, stroke="#3c6b45")
    return f'<g transform="translate({x} {y}) scale({s})">{out}</g>'


def harbour(W, H, sea):
    """Sky in bands, sea with rows of wavelets."""
    out = f'<rect width="{W}" height="{H}" fill="{BLUE}"/>'
    for at, c in ((.45, "#22557f"), (.7, "#2b648b"), (.89, "#6a9fb0"), (.945, "#dcc08a")):
        out += f'<rect y="{sea*at}" width="{W}" height="{H}" fill="{c}"/>'
    out += f'<rect y="{sea}" width="{W}" height="{H-sea}" fill="{TEAL}"/><rect y="{sea+(H-sea)*.45}" width="{W}" height="{H}" fill="#1f5a63"/>'
    rows = 6
    for r in range(rows):
        y = sea + 12 + r * (H - sea - 30) / rows
        step = 40 + 7 * r
        d = "".join(f"M{x} {y}q{step*.2} -7 {step*.4} 0t{step*.4} 0" for x in range(-20 - 17 * (r % 2), W, step))
        out += f'<path d="{d}" fill="none" stroke="{(CREAM, "#7fb7ac")[r % 2]}" stroke-width="2.600"/>'
    return out


# ---------- the six emblems, 270 x 176 with the middle at (135, 88) ----------
def ibis():  # Thoth, keeper of knowledge
    o = f'<rect width="270" height="176" fill="#3f8076"/><rect y="138" width="270" height="40" fill="#b9854a"/>' + ink("M0 138H270", w=3)
    for x, h, lean in ((50, 92, -8), (68, 74, 4), (214, 84, 7), (232, 102, -5)):
        o += ink(f"M{x} 140Q{x} {140-h*.5} {x+lean} {140-h}", w=3.5, stroke="#24472f") + ink(f"M{x+lean} {142-h}L{x+lean-15} {124-h}Q{x+lean} {110-h} {x+lean+15} {124-h}Z", OCHRE)
    o += ink("M128 104L122 126L128 146H140M150 104L150 126L156 146H168", w=4)
    o += ink("M172 72C190 80 200 94 202 108C188 108 172 104 160 96Z", UMBER)
    o += ink("M112 66C128 54 160 58 176 76C186 88 178 102 160 106C136 110 114 104 108 88C106 80 106 72 112 66Z", CREAM)
    o += ink("M124 78C142 72 160 80 168 94C152 100 132 96 124 78Z", "#d9bf8c", 1.8)
    o += ink("M114 84C100 74 118 56 108 42", w=11) + ink("M113 34a11 10 0 1 0 -21 6a11 10 0 1 0 21 -6Z", UMBER)
    o += ink("M95 34C80 36 70 48 68 68C76 56 84 48 97 46Z", UMBER) + f'<circle cx="101" cy="35" r="3" fill="{CREAM}"/>'
    return o + f'<circle cx="103" cy="20" r="7" fill="{RED}" stroke="{UMBER}" stroke-width="2"/>'


def eye():  # the Eye of Horus
    o = f'<rect width="270" height="176" fill="{CREAM}"/>'
    o += ink("M56 56C92 24 168 22 216 52L212 64C166 40 100 42 62 70Z", BLUE)
    o += ink("M54 88C86 56 160 52 222 80C176 116 98 120 54 88Z", "#fffaf0", 8)
    o += f'<circle cx="138" cy="85" r="22" fill="{BLUE}"/><circle cx="138" cy="85" r="13" fill="{UMBER}"/><circle cx="131" cy="78" r="4.500" fill="{CREAM}"/>'
    o += ink("M116 110C116 128 112 142 104 156L122 150C130 138 132 124 132 112Z", BLUE)
    o += ink("M150 112C160 134 180 148 200 146C212 144 216 130 206 126C196 124 192 134 200 137C182 140 168 124 164 109Z", RED)
    return o


def vase():  # a painted Hadra hydria
    o = f'<rect width="270" height="176" fill="{UMBER}"/>'
    for x in (62, 208):
        o += f'<circle cx="{x}" cy="88" r="25" fill="none" stroke="{OCHRE}" stroke-width="3"/>' + "".join(
            f'<path transform="rotate({a} {x} 88)" d="M{x} 86C{x-7} 78 {x-5} 70 {x} 66C{x+5} 70 {x+7} 78 {x} 86Z" fill="{(CREAM, RED)[a // 60 % 2]}"/>' for a in range(0, 360, 60))
    body = "M118 22H152L148 32C146 42 148 48 156 52C182 62 186 92 170 118C162 132 152 142 148 148H156V156H114V148H122C118 142 108 132 100 118C84 92 88 62 114 52C122 48 124 42 122 32Z"
    clay = "#d98a4b"
    o += ink("M114 54C94 38 84 62 94 78M156 54C176 38 186 62 176 78", w=9, stroke=clay)
    o += f'<clipPath id="vz"><path d="{body}"/></clipPath>' + ink(body, clay, 0)
    o += f'<g clip-path="url(#vz)"><rect x="80" y="16" width="110" height="9" fill="{RED}"/><rect x="80" y="54" width="110" height="5" fill="{UMBER}"/>'
    o += f'<rect x="80" y="104" width="110" height="5" fill="{UMBER}"/><g transform="translate(0 112)">{waves(84, 188, 0, 13, UMBER, 17)}</g><rect x="80" y="125" width="110" height="5" fill="{UMBER}"/>'
    o += "".join(f'<path d="M{a} 152L{a+5} 131L{a+10} 152Z" fill="{UMBER}"/>' for a in range(108, 160, 11))
    o += dolphin(136, 82, .62) + "</g>"
    return o + ink(body, "none", 2.5, CREAM)


def lyre():
    o = f'<rect width="270" height="176" fill="{RED}"/>'
    for s in (-1, 1):
        o += "".join(f'<path transform="translate({135+s*(100-i*4)} {140-i*21}) rotate({s*(34-i*4)})" d="M0 0C-9 -7 -9 -17 0 -25C9 -17 9 -7 0 0Z" fill="{("#e8c27a", "#d59a35")[i % 2]}"/>' for i in range(5))
    o += ink("M108 118C70 96 84 58 96 44C104 34 100 24 90 24", w=12) + ink("M162 118C200 96 186 58 174 44C166 34 170 24 180 24", w=12)
    o += ink("M108 118C70 96 84 58 96 44C104 34 100 24 90 24", w=7, stroke=OCHRE) + ink("M162 118C200 96 186 58 174 44C166 34 170 24 180 24", w=7, stroke=OCHRE)
    o += ink("M88 44H182", w=11) + ink("M88 44H182", w=6, stroke=CREAM)
    o += "".join(f'<path d="M{119+i*10.6} 47L{122+i*8.6} 118" stroke="{CREAM}" stroke-width="3.200"/>' for i in range(4))
    o += ink("M94 116C94 104 176 104 176 116C180 140 160 156 135 156C110 156 90 140 94 116Z", "#8a5229", 3)
    o += "".join(ink(d, OCHRE, 2) for d in ("M124 116H146L152 132L135 148L118 132Z", "M100 118H118L112 132L102 134Z", "M152 118H170L168 134L158 132Z"))
    return o + ink("M112 120H158", w=5, stroke=CREAM)


def euclid():  # Elements, book one, first proposition
    r, y = 46, 96
    o = f'<rect width="270" height="176" fill="{BLUE}"/>'
    o += f'<circle cx="112" cy="{y}" r="{r}" fill="#2f6f96"/><circle cx="158" cy="{y}" r="{r}" fill="#2f6f96"/>'
    o += f'<path d="M135 {y-r*.866:.1f}A{r} {r} 0 0 1 135 {y+r*.866:.1f}A{r} {r} 0 0 1 135 {y-r*.866:.1f}Z" fill="#5f9cb5"/>'
    o += f'<path d="M112 {y}L135 {y-r*.866:.1f}L158 {y}Z" fill="{OCHRE}" stroke="{RED}" stroke-width="4" stroke-linejoin="round"/>'
    o += "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{CREAM}" stroke-width="4"/>' for x in (112, 158))
    o += "".join(f'<circle cx="{a}" cy="{b}" r="4.500" fill="{CREAM}"/>' for a, b in ((112, y), (158, y), (135, y - r * .866)))
    for x in (42, 228):
        o += "".join(f'<path transform="rotate({a} {x} 88)" d="M{x} 88L{x-5} 72L{x} 58L{x+5} 72Z" fill="{(OCHRE, CREAM)[a // 45 % 2]}"/>' for a in range(0, 360, 45)) + f'<circle cx="{x}" cy="88" r="7" fill="{RED}"/>'
    return o


def temple():  # Egyptian winged sun, Greek pediment
    o = f'<rect width="270" height="176" fill="#e0ad52"/><rect y="146" width="270" height="30" fill="#9a5c33"/>'
    o += ink("M50 156H220V146H50ZM60 146H210V138H60Z", CREAM)
    o += f'<rect x="72" y="74" width="126" height="64" fill="#7a2f20"/>' + ink("M118 138V92H152V138Z", UMBER)
    for x in (76, 104, 166, 194):
        o += ink(f"M{x-6} 138L{x-5} 88H{x+5}L{x+6} 138Z", CREAM) + ink(f"M{x} 90C{x-14} 86 {x-12} 74 {x-11} 72H{x+11}C{x+12} 74 {x+14} 86 {x} 90Z", BLUE)
        o += ink(f"M{x-7} 134H{x+7}", w=4, stroke=RED)
    o += ink("M58 72H212V58H58Z", CREAM) + "".join(f'<rect x="{a}" y="61" width="6" height="9" fill="{(BLUE, RED)[(a - 62) // 11 % 2]}"/>' for a in range(62, 206, 11))
    o += ink("M52 58H218L135 18Z", CREAM, 3) + ink("M72 54H198L135 25Z", BLUE, 1.5)
    o += ink("M128 45C112 36 98 42 84 51C100 53 116 54 129 50ZM142 45C158 36 172 42 186 51C170 53 154 54 141 50Z", OCHRE, 1.5)
    return o + f'<circle cx="135" cy="45" r="8" fill="{RED}" stroke="{UMBER}" stroke-width="2"/>'


FIELDS = {
    "field-ai": (ibis, "MACHINE LEARNING", ["Building models that learn", "patterns and make predictions"], "the ibis of Thoth"),
    "field-vision": (eye, "COMPUTER VISION", ["Teaching machines to see,", "track and understand scenes"], "the Eye of Horus"),
    "field-graphics": (vase, "COMPUTER GRAPHICS", ["3D scenes, rendering and the", "geometry that drives them"], "a painted Hadra vase"),
    "field-dsp": (lyre, "SIGNAL PROCESSING", ["Filtering, analyzing and shaping", "audio and sensor signals"], "a lyre"),
    "field-math": (euclid, "APPLIED MATHEMATICS", ["Modeling real-world systems", "with equations and simulation"], "Euclid's first proposition"),
    "field-arch": (temple, "COMPUTER ARCHITECTURE", ["Designing digital hardware,", "from logic gates to processors"], "a temple with a winged sun"),
}
TW, TH, TOP = 270, 254, 176


# ---------- from drawing to stones ----------
def designs():
    """name -> (width, height, svg body)"""
    hero = harbour(880, 480, 344) + dolphin(322, 402, .62) + ship(172, 378, .86) + pharos(462, 362, .92)
    hero += lotus(66, 424, .62, 60) + lotus(98, 436, .5, 50)
    small = harbour(440, 680, 540) + pharos(96, 552, .98) + dolphin(82, 606, .62)
    out = {"hero": (880, 480, hero), "hero-mobile": (440, 680, small)}
    for name, (draw, *_) in FIELDS.items():
        out[name] = (TW, TOP, f'<g transform="translate(135 88) scale(.92) translate(-135 -88)">{draw()}</g>')
    return out


GROUND = {"field-ai": None, "field-vision": CREAM, "field-graphics": UMBER, "field-dsp": RED, "field-math": BLUE, "field-arch": None}


def rasterise(items):
    """Draw all designs on one page in Chrome and cut it up."""
    y, page, spots = 0, "", {}
    for name, (w, h, body) in items.items():
        page += (f'<svg xmlns="http://www.w3.org/2000/svg" style="position:absolute;left:0;top:{y}px" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>')
        spots[name] = (y, w, h)
        y += h + 4
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "p.html").write_text(f'<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">{page}', encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", f"--user-data-dir={tmp}/u", "--hide-scrollbars", f"--force-device-scale-factor={S}",
                        f"--window-size=900,{y}", f"--screenshot={tmp}/p.png", (Path(tmp) / "p.html").as_uri()], capture_output=True, timeout=50, check=True)
        sheet = np.asarray(Image.open(f"{tmp}/p.png").convert("RGB"), float)
    return {k: sheet[y * S:(y + h) * S, :w * S].copy() for k, (y, w, h) in spots.items()}


def place(img, fine, scale, right, bottom, W):
    """Set the bust into a scene with its lower right corner at (right, bottom)."""
    bust, m = statue(scale * S)
    h, w = m.shape
    x, y = round(right * S) - w, round(bottom * S) - h
    ty, tx = max(0, -y), max(0, -x)
    bust, m, y, x = bust[ty:, tx:], m[ty:, tx:, None], max(0, y), max(0, x)
    sy, sx = slice(y, y + m.shape[0]), slice(x, x + m.shape[1])
    img[sy, sx] = bust * m + img[sy, sx] * (1 - m)
    fine[sy, sx] = np.where(m[..., 0] > .5, 6.2, fine[sy, sx])
    ex, ey = x - tx + 171 / 460 * w, y - ty + 178 / 460 * h  # smallest stones around the eye
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    near = np.hypot((xx - ex) / 1.6, yy - ey) < 17 / 460 * h
    fine[near] = 4.4


def overlay_frame(args):
    W, H, b, unit = args
    return f'<rect width="{W}" height="{H}" fill="#ff00ff"/>{frame(W, H, b, unit) if unit else small_frame(W, H, b)}'


def webp(a, scale, quality):
    im = Image.fromarray(a.astype("uint8"))
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def lay(job):
    name, img, size, seed = job
    return name, mosaic(img, size, seed)


def svg(name, w, h, label, body, style=""):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
         f"<title>{label}</title>{style}{body}</svg>\n")
    (OUT / f"{name}.svg").write_text(s, encoding="utf-8", newline="\n")
    print(f"{name:18}{len(s)/1024:7.0f} KB", flush=True)


# ---------- icons: black-figure pottery ----------
def pottery(name, label, mark):
    clay, glaze = "#d07a43", "#21130f"
    keys = "".join(f'<path transform="rotate({i*18} 66 58) translate(66 14.500)" d="M-6.800 7.500V0H4.600V5.400H-1.800V3" fill="none" stroke="{clay}" stroke-width="1.700"/>' for i in range(20))
    body = (f'<rect width="132" height="146" rx="6" fill="{PLASTER}"/><rect x="3.500" y="3.500" width="125" height="139" rx="3" fill="none" stroke="{RED}" stroke-width="1.600"/>'
            f'<circle cx="67.500" cy="60.500" r="48" fill="#8f7350" opacity=".45"/><circle cx="66" cy="58" r="48" fill="{glaze}"/><circle cx="66" cy="58" r="46.300" fill="none" stroke="{clay}" stroke-width="1.200"/>'
            f'{keys}<circle cx="66" cy="58" r="33.500" fill="{clay}"/><circle cx="66" cy="58" r="31.300" fill="none" stroke="{glaze}" stroke-width="1.100"/>'
            f'<g fill="{glaze}">{mark}</g>' + text(label.upper(), 66, 129, 12.6, UMBER, anchor="middle", track=.2, room=118))
    svg(name, 132, 146, label, body)


GMAIL = ('<path transform="translate(66 58) scale(1.72) translate(-12 -11.950)" d="M24 5.457v13.909c0 .904-.732 1.636-1.636 1.636h-3.819V11.730L12 16.640l-6.545-4.910v9.273H1.636'
         'A1.636 1.636 0 0 1 0 19.366V5.457c0-2.023 2.309-3.178 3.927-1.964L5.455 4.640 12 9.548l6.545-4.910 1.528-1.145C21.690 2.280 24 3.434 24 5.457z"/>')
LINKEDIN = ('<path transform="translate(66 57) scale(2) translate(-11.900 -12.100)" d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414'
            'v1.561h.046c.477-.9 1.637-1.850 3.370-1.850 3.601 0 4.267 2.370 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 1 1 0-4.128 2.062 2.062 0 0 1 0 4.128zM7.119 20.452H3.555V9h3.564v11.452z"/>')
ORCID = ('<path fill-rule="evenodd" stroke="#21130f" stroke-width=".35" transform="translate(66 58) scale(2.800) translate(-12.700 -10.900)" d="M7.369 4.378c.525 0 .947.431.947.947s-.422.947-.947.947a.95.95 0 0 1-.947-.947'
         'c0-.525.422-.947.947-.947zm-.722 3.038h1.444v10.041H6.647V7.416zm3.562 0h3.900c3.712 0 5.344 2.653 5.344 5.025 0 2.578-2.016 5.025-5.325 5.025h-3.919V7.416zm1.444 1.303v7.444h2.297'
         'c3.272 0 4.022-2.484 4.022-3.722 0-2.016-1.284-3.722-4.097-3.722h-2.222z"/>')
KAGGLE = '<path transform="translate(-2 1)" d="M52 34H60V60L73.500 47H84.500L68.500 61.500L85.500 80H75L62.700 66.500L60 69V80H52Z"/>'
PALM = ("M41 86c-6-3-11-9-14-14-1.6-3 1.6-5.400 4-3l5 5-5-9c-1.700-3.300 2.400-5.700 4.400-2.700l5.600 8.400-3-9c-1-3.500 3.500-5 5-1.700l4.500 10.500c.6-3 1.500-6 3.500-7 2.400-1 4 1 3.500 4-.6 4-.5 7-1.500 11-1.500 6-6 9.500-12 7.500z")
HUG = ('<g transform="translate(66 57) scale(.74) translate(-66 -58)"><circle cx="66" cy="55" r="28"/><g fill="#d07a43"><circle cx="56" cy="49" r="4.200"/><circle cx="76" cy="49" r="4.200"/>'
       '<path d="M53 57c3 2 8 3 13 3s10-1 13-3c1 9-5 14-13 14s-14-5-13-14z"/></g>'
       f'<path transform="translate(-8 5)" d="{PALM}" stroke="#d07a43" stroke-width="2.600"/><path transform="matrix(-1 0 0 1 140 5)" d="{PALM}" stroke="#d07a43" stroke-width="2.600"/></g>')


def main():
    items = designs()
    frames = {"hero": (880, 480, 32, 30), "hero-mobile": (440, 680, 28, 28), **{k: (TW, TOP, 16, 0) for k in FIELDS}}
    art = rasterise({**items, **{f"{k}/f": (v[0], v[1], overlay_frame(v)) for k, v in (("hero", frames["hero"]), ("hero-mobile", frames["hero-mobile"]), ("tile", frames["field-ai"]))}})
    jobs = []
    for seed, name in enumerate(items, 1):
        img = art[name]
        fr = art[f"{name}/f" if name.startswith("hero") else "tile/f"]
        if not name.startswith("hero"):  # emblem ground continues under the scaled drawing
            white = (img > 252).all(-1)
            if GROUND[name]:
                img[white] = rgb(GROUND[name])
            else:
                fill = {"field-ai": ("#3f8076", "#b9854a", 134), "field-arch": ("#e0ad52", "#9a5c33", 141.4)}[name]
                yy = np.arange(img.shape[0])[:, None] / S
                img = np.where(white[..., None], np.where(yy[..., None] < fill[2], rgb(fill[0]), rgb(fill[1])), img)
        fine = np.full(img.shape[:2], 9.0 if name.startswith("hero") else 5.2)
        if name == "hero":
            place(img, fine, 1.0, 852, 452, 880)
        elif name == "hero-mobile":
            place(img, fine, .8, 416, 656, 440)
        keep = (np.abs(fr - [255, 0, 255]).sum(-1) > 200)
        img = np.where(keep[..., None], fr, img)
        fine = np.where(keep, 6.6 if name.startswith("hero") else 4.6, fine)
        jobs.append((name, img, fine, seed))
    with ProcessPoolExecutor(6) as pool:
        laid = dict(pool.map(lay, jobs))

    light = "#f8ebca"
    shadow = lambda s: f'<g transform="translate(1.400 1.800)" opacity=".75">{s("#0d1f30")}</g>' + s(light)
    twinkle = ("<style>.g{animation:g 5s ease-in-out infinite;opacity:0}@keyframes g{0%,70%,100%{opacity:0}85%{opacity:.85}}.f{animation:f 1.7s ease-in-out infinite}"
               "@keyframes f{0%,100%{opacity:.25}50%{opacity:.75}}@media(prefers-reduced-motion:reduce){.g,.f{animation:none}.f{opacity:.4}}</style>")
    rng = np.random.default_rng(3)
    who = "Mohammed Hossam Soliman, Communications and Information Engineering, Zewail City"
    for name, W, H, x, y, s, gap, sub, sea, fire, reach in (("hero", 880, 480, 60, 78, 46.5, 49, 18, 350, (462, 362 - 208 * .92, .92), 480),
                                                             ("hero-mobile", 440, 680, 50, 74, 49, 51, 18, 560, (96, 552 - 208 * .98, .98), 150)):
        def letters(c):
            t = text("Hi, I'm", x, y, sub * 1.25, c, ITALIC)
            for i, word in enumerate(("MOHAMMED", "HOSSAM", "SOLIMAN")):
                t += text(word, x - 1, y + gap * (i + 1) + 2, s, c, track=.8, room=(388 if name == "hero" else 412) - x)
            return t + "".join(text(l, x, y + gap * 3 + sub * (1.8 + 1.3 * i), sub, c, BODY) for i, l in enumerate(("Communications and Information", "Engineering at Zewail City")))
        glints = "".join(f'<rect class="g" x="{rng.uniform(50, reach):.0f}" y="{rng.uniform(sea, H-46):.0f}" width="4" height="4" transform-origin="center" fill="#fff6d8" style="animation-delay:{-rng.uniform(0, 5):.1f}s"/>' for _ in range(22))
        glow = f'<radialGradient id="h"><stop stop-color="#ffd98a" stop-opacity=".95"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient><circle class="f" cx="{fire[0]}" cy="{fire[1]:.0f}" r="{34*fire[2]:.0f}" fill="url(#h)"/>'
        svg(name, W, H, who, f'<image width="{W}" height="{H}" href="{webp(laid[name], .8, 72)}"/>{glow}{glints}{shadow(letters)}', twinkle)

    for name, (_, title, lines, emblem) in FIELDS.items():
        body = (f'<rect width="{TW}" height="{TH}" fill="{PLASTER}"/><image width="{TW}" height="{TOP}" href="{webp(laid[name], .85, 74)}"/>'
                f'<path d="M3 {TOP}V{TH-3}H{TW-3}V{TOP}" fill="none" stroke="{UMBER}" stroke-width="5"/><path d="M8.500 {TOP+4}V{TH-8.5}H{TW-8.5}V{TOP+4}Z" fill="none" stroke="{RED}" stroke-width="1.500"/>'
                + text(title, 135, 201, 14.8, "#8c2f1d", anchor="middle", track=.1, room=246)
                + "".join(text(l, 135, 219 + 17 * i, 14.2, UMBER, BODY, "middle", room=246) for i, l in enumerate(lines)))
        svg(name, TW, TH, f"{title.capitalize()}: {' '.join(lines)}", body)

    pottery("app-email", "Email", GMAIL)
    pottery("app-linkedin", "LinkedIn", LINKEDIN)
    pottery("app-orcid", "ORCID", ORCID)
    pottery("app-huggingface", "Hugging Face", HUG)
    pottery("app-kaggle", "Kaggle", KAGGLE)


if __name__ == "__main__":
    main()
