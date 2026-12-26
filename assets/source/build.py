"""Builds every image in assets/. Run: python assets/source/build.py

Alexandrian style: tessera mosaics and black-figure pottery, with moving parts.
Motion is CSS inside each SVG and stops for people who prefer reduced motion.
 Needs numpy, scipy, pillow, fonttools, Google Chrome, and the Perpetua
Titling and Palatino fonts from Windows. All lettering becomes outlines.
"""
import base64
import io
import subprocess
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

from mosaic import mosaic, rgb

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
    """The lighthouse: square, octagonal and round storeys with the fire on top. (x, y) is its foot."""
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


def palm(x, y, s):
    out = ink("M0 0C4 -24 2 -48 -4 -70", w=7, stroke="#7a4a2a")
    out += "".join(f'<path transform="translate(-4 -70) rotate({a})" d="M0 0C10 -12 28 -12 40 4C26 0 12 2 0 0Z" fill="#3c6b45" stroke="{UMBER}" stroke-width="1.500"/>' for a in (-200, -160, -120, -70, -20, 20))
    return f'<g transform="translate({x} {y}) scale({s})">{out}</g>'


def temple(x, y, s):
    o = ink("M-85 0H85V-10H-85Z", CREAM) + '<rect x="-63" y="-76" width="126" height="66" fill="#7a2f20"/>'
    for a in (-59, -31, 31, 59):
        o += ink(f"M{a-6} -10L{a-5} -60H{a+5}L{a+6} -10Z", CREAM) + ink(f"M{a} -58C{a-14} -62 {a-12} -74 {a-11} -76H{a+11}C{a+12} -74 {a+14} -62 {a} -58Z", BLUE)
    o += ink("M-77 -76H77V-90H-77Z", OCHRE) + ink("M-83 -90H83L0 -130Z", CREAM, 3) + ink("M-60 -95H60L0 -122Z", RED, 1.5)
    return f'<g transform="translate({x} {y}) scale({s})">{o}</g>'


def harbour(W, H, sea):
    """Night sky in bands over a still sea; everything that moves is laid separately."""
    out = f'<rect width="{W}" height="{H}" fill="#173f66"/>'
    for at, c in ((.45, "#1d4e78"), (.7, "#2b648b"), (.89, "#6a9fb0"), (.945, "#dcc08a")):
        out += f'<rect y="{sea*at}" width="{W}" height="{H}" fill="{c}"/>'
    return out + f'<rect y="{sea}" width="{W}" height="{H-sea}" fill="{TEAL}"/><rect y="{sea+(H-sea)*.45}" width="{W}" height="{H}" fill="#1f5a63"/>'


def crests(W, H, r):
    """One row of wavelets, wider than the picture so it can roll."""
    step = 42 + 8 * r
    d = "".join(f"M{x} {H/2+2}q{step*.2} -8 {step*.4} 0t{step*.4} 0" for x in range(4, W - step, step))
    return f'<path d="{d}" fill="none" stroke="{(CREAM, "#8cc4b8")[r % 2]}" stroke-width="3"/>'


# ---------- the six panels: drawing area 18..252 by 18..158 ----------
PW, PH, TH = 270, 176, 254
LAYERS = [[(46, y) for y in (48, 88, 128)], [(105, y) for y in (34, 70, 106, 142)], [(165, y) for y in (34, 70, 106, 142)], [(224, y) for y in (64, 112)]]


def network():
    o = f'<rect width="{PW}" height="{PH}" fill="#173f66"/>'
    for a, b in zip(LAYERS, LAYERS[1:]):
        o += "".join(f'<path d="M{p[0]} {p[1]}L{q[0]} {q[1]}" stroke="#78b4c8" stroke-width="2.400"/>' for p in a for q in b)
    for layer, c in zip(LAYERS, (OCHRE, CREAM, CREAM, "#d4553a")):
        o += "".join(f'<circle cx="{x}" cy="{y}" r="12" fill="{c}" stroke="{UMBER}" stroke-width="3"/>' for x, y in layer)
    return o


def detection():
    o = f'<rect width="{PW}" height="{PH}" fill="#8fbdc0"/><rect y="126" width="{PW}" height="50" fill="#c9a266"/>' + ink("M0 126H270", w=2.5)
    # cat
    o += ink("M98 136C116 134 114 108 102 104", w=8, stroke="#c8692f")
    o += ink("M58 142C50 112 58 92 76 92C94 92 102 112 94 142Z", "#d9803f", 2.5) + ink("M66 142C62 124 68 112 76 112C84 112 90 124 86 142Z", CREAM, 0)
    o += ink("M54 82L50 50L66 60C72 57 80 57 86 60L102 50L98 82C96 96 86 102 76 102C66 102 56 96 54 82Z", "#d9803f", 2.5)
    o += f'<circle cx="67" cy="77" r="4.500" fill="{UMBER}"/><circle cx="85" cy="77" r="4.500" fill="{UMBER}"/>' + ink("M73 86H79L76 90Z", RED, 1) + ink("M70 94Q76 98 82 94", w=2)
    # car
    o += ink("M140 122C138 104 146 100 158 98L172 78H212L228 98C240 100 244 106 243 122Z", RED, 2.5)
    o += ink("M167 97L177 83H191V97ZM196 97V83H209L219 97Z", CREAM, 2) + ink("M236 106H242V113H236Z", OCHRE, 1)
    for x in (165, 218):
        o += f'<circle cx="{x}" cy="123" r="13" fill="{UMBER}"/><circle cx="{x}" cy="123" r="6" fill="{CREAM}"/>'
    return o


def workspace():
    o = f'<rect width="{PW}" height="{PH}" fill="#21384f"/><rect y="104" width="{PW}" height="72" fill="#2f5a70"/>'
    o += "".join(f'<path d="M{135+a*16} 104L{135+a*52} 176" stroke="#8fc0c4" stroke-width="2"/>' for a in range(-8, 9))
    o += "".join(f'<path d="M0 {y}H270" stroke="#8fc0c4" stroke-width="2"/>' for y in (104, 112, 124, 142, 164))
    for d, c, t, x, y in (("M38 140L66 148", "#e0553a", "X", 74, 154), ("M38 140V108", "#8cc152", "Y", 38, 102), ("M38 140L22 154", "#6bb0e0", "Z", 27, 134)):
        o += ink(d, w=5, stroke=c) + text(t, x, y, 13, c, anchor="middle")
    return o + f'<circle cx="38" cy="140" r="4.500" fill="{CREAM}"/>'


def cube(f, frames=16):
    a0, tilt, r = np.pi / 2 * f / frames + .3, np.radians(27), 47
    def pt(k, up):
        a = a0 + k * np.pi / 2
        x, z = r * np.cos(a), r * np.sin(a)
        return x + 75, 74 - (up * np.cos(tilt) * 1.0 - z * np.sin(tilt)), z
    o = '<ellipse cx="78" cy="120" rx="54" ry="15" fill="#101c28" opacity=".55"/>'
    h = 33
    poly = lambda ps, c: ink("M" + "L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in ps) + "Z", c, 3)
    for k in range(4):
        mid = a0 + (k + .5) * np.pi / 2
        if np.sin(mid) > 0:
            v = (np.cos(mid + .5) + 1) / 2  # lit from the right
            col = np.array([rgb("#7a2417"), rgb("#e06a44")])
            c = "#" + "".join(f"{int(q):02x}" for q in col[0] + (col[1] - col[0]) * (1 - v))
            o += poly([pt(k, h), pt(k + 1, h), pt(k + 1, -h), pt(k, -h)], c)
    o += poly([pt(k, h) for k in range(4)], "#f0b84e")
    for k in range(4):
        for up in (h, -h):
            x, y, z = pt(k, up)
            if up > 0 or z > 0:
                o += f'<rect x="{x-4:.1f}" y="{y-4:.1f}" width="8" height="8" fill="{CREAM}" stroke="{UMBER}" stroke-width="1.500"/>'
    return o


def scope():
    o = f'<rect width="{PW}" height="{PH}" fill="{UMBER}"/>'
    o += "".join(f'<path d="M{x} 0V88" stroke="#4d3830" stroke-width="2"/>' for x in range(30, 260, 21)) + "".join(f'<path d="M0 {y}H270" stroke="#4d3830" stroke-width="2"/>' for y in (30, 52, 74))
    return o + f'<rect y="88" width="{PW}" height="88" fill="#1b2f3d"/>' + ink("M0 88H270", w=3, stroke=OCHRE)


def sine():  # one period, repeated side by side
    x = np.linspace(-6, 90, 70)
    y = 27 - 13 * np.sin(2 * np.pi * x / 84) - 6.5 * np.sin(6 * np.pi * x / 84)
    return ink("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in zip(x, y)), w=5, stroke="#5fd0b4")


def bars():  # equalizer columns, full height; each slides behind its window
    return "".join(f'<rect x="{i*18}" width="13" height="64" fill="#d4553a"/><rect x="{i*18}" y="16" width="13" height="48" fill="{OCHRE}"/><rect x="{i*18}" y="36" width="13" height="28" fill="#4fae93"/>' for i in range(13))


GRAPH = [(x, 118 - 62 * np.exp(-((x - 92) / 30) ** 2) - 14 * np.exp(-((x - 158) / 16) ** 2)) for x in np.linspace(36, 178, 60)]


def graph():
    o = f'<rect width="{PW}" height="{PH}" fill="{CREAM}"/>'
    f = lambda x: np.interp(x, *zip(*GRAPH))
    o += "".join(f'<rect x="{x}" y="{f(x+6):.1f}" width="12" height="{134-f(x+6):.1f}" fill="{("#e3a94f", "#efc67c")[i % 2]}" stroke="#b9792a" stroke-width="1.500"/>' for i, x in enumerate(range(50, 146, 12)))
    o += ink("M32 26V134H184", w=4) + ink("M26 34L32 22L38 34M176 128L188 134L176 140", w=3.5)
    return o + ink("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in GRAPH), w=5, stroke="#1d5f95")


def chip():
    o = f'<rect width="{PW}" height="{PH}" fill="#2c6650"/>'
    for t in TRACES:
        o += f'<path d="{"M" + "L".join(f"{x} {y}" for x, y in t)}" fill="none" stroke="#e0b04e" stroke-width="4" stroke-linejoin="round"/>'
        o += f'<circle cx="{t[-1][0]}" cy="{t[-1][1]}" r="6.500" fill="#e0b04e" stroke="{UMBER}" stroke-width="1.500"/>'
    o += "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{CREAM}" stroke="{UMBER}" stroke-width="1.200"/>' for i in range(5)
                 for x, y, w, h in ((99 + i * 15, 38, 8, 12), (99 + i * 15, 126, 8, 12), (82, 55 + i * 15, 12, 8), (176, 55 + i * 15, 12, 8)))
    o += f'<rect x="92" y="48" width="86" height="80" rx="4" fill="{UMBER}"/><rect x="99" y="55" width="72" height="66" fill="none" stroke="#e0b04e" stroke-width="2.500"/>'
    return o + text("CPU", 135, 98, 29, CREAM, anchor="middle")


TRACES = ([[(82, 59 + i * 15), (70 - 8 * abs(i - 2), 59 + i * 15), (56 - 8 * abs(i - 2), 59 + i * 15 + (i - 2) * 9), (32, 59 + i * 15 + (i - 2) * 9)] for i in range(5)]
          + [[(188, 59 + i * 15), (200 + 8 * abs(i - 2), 59 + i * 15), (214 + 8 * abs(i - 2), 59 + i * 15 + (i - 2) * 9), (238, 59 + i * 15 + (i - 2) * 9)] for i in range(5)])


FIELDS = {
    "field-ai": (network, "MACHINE LEARNING", ["Building models that learn", "patterns and make predictions"]),
    "field-vision": (detection, "COMPUTER VISION", ["Teaching machines to see,", "track and understand scenes"]),
    "field-graphics": (workspace, "COMPUTER GRAPHICS", ["3D scenes, rendering and the", "geometry that drives them"]),
    "field-dsp": (scope, "SIGNAL PROCESSING", ["Filtering, analyzing and shaping", "audio and sensor signals"]),
    "field-math": (graph, "APPLIED MATHEMATICS", ["Modeling real-world systems", "with equations and simulation"]),
    "field-arch": (chip, "COMPUTER ARCHITECTURE", ["Designing digital hardware,", "from logic gates to processors"]),
}
FRAMES = 16


# ---------- from drawing to stones ----------
def designs():
    """name -> (width, height, drawing, stone size). Undrawn ground stays transparent."""
    land = lambda x0, x1, y: ink(f"M{x0} {y+16}C{x0+20} {y-2} {x0+50} {y-6} {x0+90} {y-6}H{x1}V{y+16}Z", "#a8703f", 2.5)
    stars = lambda pts: "".join(f'<path transform="translate({x} {y})" d="M0 -8L2 -2L8 0L2 2L0 8L-2 2L-8 0L-2 -2Z" fill="#f3d58a"/>' for x, y in pts)
    out = {
        "hero": (880, 480, harbour(880, 480, 344) + stars(STARS["hero"]) + land(520, 900, 362) + palm(842, 360, .8) + temple(770, 358, .62) + pharos(632, 368, 1.38), 8.4),
        "hero-mobile": (440, 680, harbour(440, 680, 560) + stars(STARS["hero-mobile"]) + land(150, 460, 578) + palm(392, 576, .8) + pharos(286, 584, 1.12), 8.4),
        "hero/f": (880, 480, frame(880, 480, 32, 30), 6.6), "hero-mobile/f": (440, 680, frame(440, 680, 28, 28), 6.6),
        "tile/f": (PW, PH, small_frame(PW, PH, 16), 4.6),
        "ship": (150, 124, ship(74, 104, 1), 5.4), "dolphin": (128, 80, dolphin(66, 38, 1), 5.2),
        "sine": (84, 54, sine(), 4.6), "bars": (232, 64, bars(), 5),
        "pi": (50, 44, text("π", 25, 36, 62, RED, "times.ttf", "middle"), 4.6), "sum": (44, 52, text("Σ", 22, 44, 54, "#1d5f95", "timesbd.ttf", "middle"), 4.6),
        "int": (34, 66, text("∫", 17, 49, 54, "#2f7672", "timesbd.ttf", "middle", extra='stroke="#2f7672" stroke-width="3.200"'), 4.6),
    }
    out |= {f"crest{r}": (940, 16, crests(940, 16, r), 5.6) for r in range(4)}
    out |= {f"cube{i:02}": (150, 142, cube(i, FRAMES), 5.2) for i in range(FRAMES)}
    out |= {k: (PW, PH, v[0](), 5.2) for k, v in FIELDS.items()}
    return out


STARS = {"hero": [(470, 70), (540, 130), (560, 62), (730, 80), (800, 140), (770, 60), (820, 70), (510, 200), (720, 180), (830, 210)],
         "hero-mobile": [(390, 70), (340, 150), (70, 330), (150, 380), (380, 330), (400, 420), (90, 440), (200, 330)]}


def rasterise(items):
    """Draw all designs on one transparent page in Chrome and cut it up."""
    y, page, spots = 0, "", {}
    for name, (w, h, body, _) in items.items():
        page += f'<svg xmlns="http://www.w3.org/2000/svg" style="position:absolute;left:0;top:{y}px" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{body}</svg>'
        spots[name] = (y, w, h)
        y += h + 4
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / "p.html").write_text(f'<!doctype html><meta charset="utf-8"><body style="margin:0">{page}', encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", f"--user-data-dir={tmp}/u", "--hide-scrollbars", f"--force-device-scale-factor={S}", "--default-background-color=00000000",
                        f"--window-size=960,{y}", f"--screenshot={tmp}/p.png", (Path(tmp) / "p.html").as_uri()], capture_output=True, timeout=50, check=True)
        sheet = np.asarray(Image.open(f"{tmp}/p.png").convert("RGBA"), float)
    return {k: sheet[y * S:(y + h) * S, :w * S].copy() for k, (y, w, h) in spots.items()}


def webp(a, scale, quality):
    im = Image.fromarray(a.astype("uint8"), "RGBA")
    if a[..., 3].min() == 255:
        im = im.convert("RGB")
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=5)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def lay(job):
    name, img, size, seed = job
    return name, mosaic(img, size, seed)


# ---------- moving parts ----------
def stones(points, colour, start, span, dur, gap=6.6, size=4.8, cls="p"):
    """Loose tesserae along a line that light up one after another."""
    p = np.array(points, float)
    seg = np.hypot(*np.diff(p, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    at = np.arange(gap / 2, s[-1], gap)
    out = ""
    for a in at:
        i = min(np.searchsorted(s, a, "right") - 1, len(seg) - 1)
        x, y = p[i] + (p[i + 1] - p[i]) * (a - s[i]) / seg[i]
        ang = np.degrees(np.arctan2(*(p[i + 1] - p[i])[::-1]))
        out += (f'<rect class="{cls}" transform="translate({x:.1f} {y:.1f}) rotate({ang:.0f})" x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx=".8" '
                f'style="animation-delay:{start + span * a / s[-1] - dur:.2f}s"/>')
    return f'<g fill="{colour}" stroke="{UMBER}" stroke-width=".6">{out}</g>'


def picture(x, y, w, h, href, extra=""):
    return f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{href}" {extra}/>'


CALM = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"


def panel_ai(img):
    css = ".p{opacity:0;animation:p 3.2s linear infinite}@keyframes p{0%{opacity:0}3%{opacity:1}22%{opacity:0}100%{opacity:0}}.n{opacity:0;animation:n 3.2s ease-out infinite}@keyframes n{0%{opacity:0}4%{opacity:.95}26%,100%{opacity:0}}"
    routes = [((0, 1), (1, 2), (2, 1), (3, 0)), ((0, 0), (1, 1), (2, 2), (3, 0)), ((0, 2), (1, 3), (2, 0), (3, 0)), ((0, 1), (1, 0), (2, 3), (3, 0)), ((0, 2), (1, 2), (2, 2), (3, 0))]
    o, seen = "", set()
    for route in routes:
        for (a, i), (b, j) in zip(route, route[1:]):
            if (a, i, j) in seen:
                continue
            seen.add((a, i, j))
            p, q = np.array(LAYERS[a][i], float), np.array(LAYERS[b][j], float)
            u = (q - p) / np.hypot(*(q - p)) * 14
            o += stones([p + u, q - u], "#ffdf80", .2 + a * .8, .6, 3.2)
    for a, i in sorted({x for r in routes for x in r}):
        x, y = LAYERS[a][i]
        o += f'<circle class="n" cx="{x}" cy="{y}" r="{21 if a < 3 else 26}" fill="url(#h)" style="animation-delay:{a*.8-3.2:.2f}s"/>'
    return css, '<radialGradient id="h"><stop stop-color="#fffbe6"/><stop offset=".55" stop-color="#ffd86b" stop-opacity=".85"/><stop offset="1" stop-color="#ffb52e" stop-opacity="0"/></radialGradient>' + o


def panel_vision(img):
    css = (".p{animation:p 6s linear infinite}@keyframes p{0%{opacity:0}2%,78%{opacity:1}86%,100%{opacity:0}}.l{animation:l 6s linear infinite}@keyframes l{0%,24%{opacity:0}28%,78%{opacity:1}86%,100%{opacity:0}}"
           ".s{animation:s 6s ease-in-out infinite}@keyframes s{0%{transform:translateY(0);opacity:.9}24%{transform:translateY(128px);opacity:.9}27%,97%{transform:translateY(128px);opacity:0}100%{transform:translateY(0);opacity:0}}@media(prefers-reduced-motion:reduce){.s{opacity:0}}")
    o = ""
    for (x0, y0, x1, y1), c, label, d in (((42, 44, 118, 149), "#ffe14d", "CAT 98%", .3), ((130, 70, 249, 142), "#ff8a5c", "CAR 95%", .7)):
        o += stones([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], c, d, .9, 6, 6)
        o += f'<g class="l" style="animation-delay:{d-.3-6:.1f}s"><rect x="{x0-3}" y="{y0-19}" width="66" height="17" rx="2" fill="{UMBER}" stroke="{c}" stroke-width="1.500"/>' + text(label, x0 + 30, y0 - 6.4, 11.6, c, anchor="middle", room=62) + "</g>"
    o += '<g class="s"><rect x="17" y="17" width="236" height="4" fill="#fffbe0"/><rect x="17" y="5" width="236" height="12" fill="#fff2a8" opacity=".35"/></g>'
    return css, o


def panel_graphics(img):
    step = 100 / FRAMES
    css = f".q{{opacity:0;animation:q 3.2s linear infinite}}@keyframes q{{0%,{step:.2f}%{{opacity:1}}{step+.01:.2f}%,100%{{opacity:0}}}}@media(prefers-reduced-motion:reduce){{.k{{opacity:1}}}}"
    o = "".join(picture(66, 14, 150, 142, img(f"cube{i:02}", .8, 62), f'class="q{" k" if i == 0 else ""}" style="animation-delay:{i*3.2/FRAMES-3.2:.2f}s"') for i in range(FRAMES))
    return css, o


def panel_dsp(img):
    rng = np.random.default_rng(5)
    css = ".w{animation:w 2.6s linear infinite}@keyframes w{to{transform:translateX(-84px)}}"
    wave = "".join(f'<use href="#v" x="{i*84}"/>' for i in range(5))
    o = f'<defs>{picture(0, 0, 84, 54, img("sine", 1, 78), "id=" + chr(34) + "v" + chr(34))}</defs><g transform="translate(0 25)"><g class="w">{wave}</g></g>'
    sheet = img("bars", 1, 74)
    o += f'<defs>{picture(0, 0, 232, 64, sheet, "id=" + chr(34) + "b" + chr(34))}</defs>'
    env = [.35, .55, .8, .95, .8, .6, .75, .9, .7, .5, .6, .4, .25]
    for i in range(13):
        lv = [np.clip(env[i] * rng.uniform(.55, 1.15), .12, 1) for _ in range(5)]
        keys = "".join(f"{k*20}%{{transform:translateY({64*(1-v):.0f}px)}}" for k, v in enumerate(lv + lv[:1]))
        back = keys.replace("translateY(", "translateY(-")
        css += f"@keyframes a{i}{{{back}}}.a{i}{{transform:translateY({-64*(1-env[i]):.0f}px);animation:a{i} {2.2+.17*(i%4):.2f}s ease-in-out infinite}}"
        css += f"@keyframes b{i}{{{keys}}}.b{i}{{transform:translateY({64*(1-env[i]):.0f}px);animation:b{i} {2.2+.17*(i%4):.2f}s ease-in-out infinite}}"
        o += (f'<clipPath id="c{i}"><rect x="{i*18-1}" width="15" height="64"/></clipPath><clipPath id="z{i}"><rect x="{i*18-1}" y="0" width="15" height="64"/></clipPath>'
              f'<g transform="translate(20 94)"><g clip-path="url(#z{i})"><g class="b{i}" clip-path="url(#c{i})"><g class="a{i}"><use href="#b"/></g></g></g></g>')
    return css, o


def panel_math(img):
    css = (".p{opacity:0;animation:p 3.6s linear infinite}@keyframes p{0%{opacity:0}3%{opacity:1}22%,100%{opacity:0}}"
           ".u{animation:u 3.6s ease-in-out infinite alternate}@keyframes u{from{transform:translateY(-3px)}to{transform:translateY(4px)}}")
    o = stones(GRAPH, "#ff6a45", 0, 2.6, 3.6, 5.6, 5.6)
    for name, x, y, w, h, d in (("sum", 203, 20, 44, 52, 0), ("int", 172, 32, 34, 66, -1.4), ("pi", 200, 88, 50, 44, -2.6)):
        o += f'<g class="u" style="animation-delay:{d}s">{picture(x, y, w, h, img(name, 1, 78))}</g>'
    return css, o


def panel_arch(img):
    css = ".p{opacity:0;animation:p 2.6s linear infinite}@keyframes p{0%{opacity:0}4%{opacity:1}24%,100%{opacity:0}}.g{animation:g 1.3s ease-in-out infinite alternate}@keyframes g{from{opacity:.1}to{opacity:.6}}"
    o = '<radialGradient id="h"><stop stop-color="#ffe08a" stop-opacity=".9"/><stop offset="1" stop-color="#ffb52e" stop-opacity="0"/></radialGradient><ellipse class="g" cx="135" cy="88" rx="42" ry="30" fill="url(#h)"/>'
    for i, t in enumerate(TRACES):
        way = t[::-1] if i < 5 else t  # data flows in on the left, out on the right
        o += stones(way, "#fff3b8", (.31 * (i % 5) * 2) % 1.6 + (1 if i >= 5 else 0), .8, 2.6, 6, 5)
    return css, o


PANELS = {"field-ai": panel_ai, "field-vision": panel_vision, "field-graphics": panel_graphics, "field-dsp": panel_dsp, "field-math": panel_math, "field-arch": panel_arch}


def banner(name, W, H, img, x, y, s, gap, sub, sea, fire, ships, leap, room):
    b = 32 if name == "hero" else 28
    rng = np.random.default_rng(3)
    fx, fy, fs = fire
    css = (".f{animation:f 1.6s ease-in-out infinite}@keyframes f{0%,100%{opacity:.55}30%{opacity:.95}60%{opacity:.65}80%{opacity:1}}"
           f".r{{transform-origin:{fx}px {fy}px;animation:r 9s ease-in-out infinite}}@keyframes r{{0%,100%{{transform:scaleX(1);opacity:.75}}16%{{opacity:.6}}25%{{transform:scaleX(.1);opacity:0}}34%{{opacity:.6}}50%{{transform:scaleX(-1);opacity:.75}}66%{{opacity:.6}}75%{{transform:scaleX(-.1);opacity:0}}84%{{opacity:.6}}}}"
           ".g{animation:g 4s ease-in-out infinite}@keyframes g{0%,60%,100%{opacity:0}80%{opacity:.95}}"
           ".c{animation:c 5s ease-in-out infinite alternate}@keyframes c{from{transform:translateX(-26px)}to{transform:translateX(0)}}"
           ".o{transform-box:fill-box;transform-origin:50% 90%;animation:o 3.4s ease-in-out infinite alternate}@keyframes o{from{transform:rotate(-2.5deg) translateY(2px)}to{transform:rotate(2.5deg) translateY(-2px)}}")
    out = picture(0, 0, W, H, img(name, .8, 70))
    out += (f'<radialGradient id="h"><stop stop-color="#fff0b8"/><stop offset=".3" stop-color="#ffd070" stop-opacity=".7"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="k" gradientUnits="userSpaceOnUse" x1="{fx}" y1="0" x2="{fx-W*.62:.0f}" y2="0"><stop stop-color="#fff0b8" stop-opacity=".75"/><stop offset="1" stop-color="#fff0b8" stop-opacity="0"/></linearGradient>'
            f'<g class="r"><path d="M{fx} {fy-3}L{fx-W*.62:.0f} {fy-62}V{fy+50}L{fx} {fy+3}Z" fill="url(#k)"/><path transform="matrix(-1 0 0 1 {2*fx} 0)" d="M{fx} {fy-3}L{fx-W*.62:.0f} {fy-62}V{fy+50}L{fx} {fy+3}Z" fill="url(#k)"/></g>'
            f'<circle class="f" cx="{fx}" cy="{fy}" r="{36*fs:.0f}" fill="url(#h)"/>')
    out += "".join(f'<path class="g" transform="translate({a} {c})" d="M0 -11L2 -2L11 0L2 2L0 11L-2 2L-11 0L-2 -2Z" fill="#fff6d0" style="animation-delay:{-rng.uniform(0, 4):.1f}s"/>' for a, c in STARS[name])
    out += f'<defs>{picture(0, 0, 150, 124, img("ship", 1, 78), "id=" + chr(34) + "ship" + chr(34))}</defs>'
    rows = [sea + 6 + (H - b - sea - 22) * q for q in (0, .3, .62, .95)]
    crest = lambda r: (f'<g class="c" style="animation-duration:{4.2+r*.9:.1f}s;animation-delay:{-r*1.7:.1f}s">' + picture(0, round(rows[r]), 940, 16, img(f"crest{r}", .8, 66)) + "</g>")
    lx, ly, span, high, ds = leap
    css += (f".d{{transform:translate({span*.5:.0f}px,{-high}px);animation:d 7s linear infinite}}@keyframes d{{" + "".join(
        f"{4*k}%{{transform:translate({span*k/8:.0f}px,{-high*(1-(k/4-1)**2)+ (0 if 0<k<8 else 60):.0f}px) rotate({-48+96*k/8:.0f}deg)}}" for k in range(9)) + f"100%{{transform:translate({span}px,60px) rotate(48deg)}}}}")
    jump = (f'<clipPath id="w"><rect x="0" y="0" width="{W}" height="{ly}"/></clipPath><g clip-path="url(#w)"><g transform="translate({lx} {ly})"><g class="d">'
            + picture(-64 * ds, -40 * ds, 128 * ds, 80 * ds, img("dolphin", 1, 78)) + "</g></g></g>")
    out += crest(0)
    for i, (sy, sc, dur, start) in enumerate(ships):
        css += f".s{i}{{transform:translateX({start*W:.0f}px);animation:s{i} {dur}s linear infinite;animation-delay:{-dur*(start*W+150*sc)/(W+150*sc):.1f}s}}@keyframes s{i}{{from{{transform:translateX({-150*sc:.0f}px)}}to{{transform:translateX({W}px)}}}}"
        out += f'<g class="s{i}"><g transform="translate(0 {sy}) scale({sc})"><g class="o" style="animation-delay:{-i*1.3}s"><use href="#ship"/></g></g></g>' + crest(1 + i)
        if i == 0:
            out += jump
    out += crest(3)
    out += picture(0, 0, W, H, img(f"{name}/f", .8, 70))

    def letters(c):
        t = text("Hi, I'm", x, y, sub * 1.25, c, ITALIC)
        for i, word in enumerate(("MOHAMMED", "HOSSAM", "SOLIMAN")):
            t += text(word, x - 1, y + gap * (i + 1) + 2, s, c, track=.8, room=room)
        return t + "".join(text(l, x, y + gap * 3 + sub * (1.8 + 1.3 * i), sub, c, BODY) for i, l in enumerate(("Communications and Information", "Engineering at Zewail City")))
    out += f'<g transform="translate(1.400 1.800)" opacity=".8">{letters("#0a1826")}</g>' + letters("#f8ebca")
    svg(name, W, H, "Mohammed Hossam Soliman, Communications and Information Engineering, Zewail City", out, f"<style>{css}{CALM}</style>")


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
            f'<g class="t">{keys}</g><circle cx="66" cy="58" r="33.500" fill="{clay}"/><circle cx="66" cy="58" r="31.300" fill="none" stroke="{glaze}" stroke-width="1.100"/>'
            f'<g fill="{glaze}">{mark}</g>' + text(label.upper(), 66, 129, 12.6, UMBER, anchor="middle", track=.2, room=118))
    svg(name, 132, 146, label, body, f"<style>.t{{transform-origin:66px 58px;animation:t 36s linear infinite}}@keyframes t{{to{{transform:rotate(360deg)}}}}{CALM}</style>")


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
    art = rasterise(items)
    # same seed for every cube frame, so only the cube moves
    jobs = [(k, art[k], v[3], 99 if k.startswith("cube") else i) for i, (k, v) in enumerate(items.items(), 1)]
    jobs.sort(key=lambda j: -j[1].size)
    with ProcessPoolExecutor(7) as pool:
        laid = dict(pool.map(lay, jobs))
    img = lambda name, scale, quality: webp(laid[name], scale, quality)

    banner("hero", 880, 480, img, 62, 82, 54, 55, 19, 344, (632, 368 - 208 * 1.38, 1.38), [(307, .62, 80, .14), (334, .98, 50, .5)], (300, 402, 130, 46, .58), 450)
    banner("hero-mobile", 440, 680, img, 50, 74, 49, 51, 18, 560, (286, 584 - 208 * 1.12, 1.12), [(522, .6, 56, .02), (548, .86, 38, .42)], (108, 612, 80, 44, .55), 362)

    border = img("tile/f", .85, 74)
    for name, (_, title, lines) in FIELDS.items():
        css, moving = PANELS[name](img)
        size = 18
        while True:
            try:
                head = text(title, 135, 201.5, size, "#8c2f1d", anchor="middle", track=.1, room=242)
                break
            except AssertionError:
                size -= .2
        body = (f'<rect width="{PW}" height="{TH}" fill="{PLASTER}"/>{picture(0, 0, PW, PH, img(name, .85, 72))}{moving}{picture(0, 0, PW, PH, border)}'
                f'<path d="M3 {PH}V{TH-3}H{PW-3}V{PH}" fill="none" stroke="{UMBER}" stroke-width="5"/><path d="M8.500 {PH+4}V{TH-8.5}H{PW-8.5}V{PH+4}Z" fill="none" stroke="{RED}" stroke-width="1.500"/>'
                + head + "".join(text(l, 135, 219 + 17 * i, 14.2, UMBER, BODY, "middle", room=246) for i, l in enumerate(lines)))
        svg(name, PW, TH, f"{title.capitalize()}: {' '.join(lines)}", body, f"<style>{css}{CALM}</style>")

    pottery("app-email", "Email", GMAIL)
    pottery("app-linkedin", "LinkedIn", LINKEDIN)
    pottery("app-orcid", "ORCID", ORCID)
    pottery("app-huggingface", "Hugging Face", HUG)
    pottery("app-kaggle", "Kaggle", KAGGLE)


if __name__ == "__main__":
    main()
