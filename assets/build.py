"""Draws every SVG in this folder. Run: python assets/build.py

Needs numpy, fonttools and a copy of the variable Inter font. All lettering is
converted to outlines, so the images look the same on every device.
"""
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).parent
FONT = os.environ.get(
    "INTER_FONT",
    r"C:/Program Files/Blender Foundation/Blender 4.5/4.5/datafiles/fonts/Inter.woff2",
)

NIGHT, DEEP, PAPER, MUTED, INK = "#06191d", "#0d3238", "#f4faf7", "#a9c4c0", "#0b2125"
CORAL, AMBER, LIME, AQUA, SKY, PINK = (
    "#ff7a66", "#ffb93d", "#c4e552", "#45dcc2", "#6bb6ff", "#ff93c7")

STATIC = False  # True while drawing the still copy used for reduced motion


# ---------- helpers ----------
def n(v):
    s = f"{v:.1f}"
    s = s[:-2] if s.endswith(".0") else s
    return "0" if s == "-0" else s


@lru_cache(None)
def font(weight, opsz):
    return instantiateVariableFont(TTFont(FONT), {"wght": weight, "opsz": opsz})


def text(s, x, y, size, weight=600, fill=PAPER, anchor="start", track=0.0, extra=""):
    f = font(weight, 32 if size >= 24 else 14)
    cmap, glyphs, k = f.getBestCmap(), f.getGlyphSet(), size / f["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    width = sum(glyphs[g].width * k + track for g in names) - track
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for g in names:
        glyphs[g].draw(TransformPen(pen, Transform(k, 0, 0, -k, x, y)))
        x += glyphs[g].width * k + track
    text.width = width
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def anim(attr, values, dur, extra=""):
    if STATIC:
        return ""
    return (f'<animate attributeName="{attr}" dur="{dur}s" repeatCount="indefinite" '
            f'values="{";".join(values)}" {extra}/>')


def smooth(xs, ys):
    """Cubic path through samples, tangents from the neighbours."""
    m = np.gradient(ys, xs)
    d = [f"M{n(xs[0])} {n(ys[0])}"]
    for i in range(len(xs) - 1):
        h = (xs[i + 1] - xs[i]) / 3
        d.append(f"C{n(xs[i]+h)} {n(ys[i]+m[i]*h)} {n(xs[i+1]-h)} {n(ys[i+1]-m[i+1]*h)} "
                 f"{n(xs[i+1])} {n(ys[i+1])}")
    return "".join(d)


def mix(a, b, t):
    a, b = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) for c in (a, b))
    return "#" + "".join(f"{int(round(v)):02x}" for v in a + (b - a) * np.clip(t, 0, 1))


def write(name, w, h, label, scene, over="", defs=""):
    """scene() is drawn twice: moving, and still for people who prefer that."""
    global STATIC
    STATIC = False
    moving = scene()
    STATIC = True
    still = scene()
    STATIC = False
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
           f'role="img" aria-label="{label}"><title>{label}</title>'
           '<style>.s{display:none}@media(prefers-reduced-motion:reduce){.m{display:none}.s{display:inline}}</style>'
           f'<defs>{defs}</defs>')
    svg += moving if moving == still else f'<g class="m">{moving}</g><g class="s">{still}</g>'
    svg += over + "</svg>\n"
    (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{name:22}{len(svg)/1024:7.1f} KB")


# ---------- hero: one pulse, split into the six waves that add up to it ----------
FIELDS = [("AI and machine learning", CORAL), ("Vision and robotics", AMBER),
          ("Computer graphics", LIME), ("Signal processing", AQUA),
          ("Applied mathematics", SKY), ("Computer architecture", PINK)]


def hero(name, W, H, yc, rows, x0, x1, xe, L, amp, lettering, label_size, T=7.0):
    sid = lambda: "s" if STATIC else "m"
    k = 2 * np.pi / L
    phase0 = x0 * 0.62  # where the pulse sits at t = 0

    def scene():
        out = []
        # the pulse: six equal cosines in step, sliding right as one shape
        xs = np.arange(-L - 40, x1 + 60, L / 60)
        ys = yc - amp * sum(np.cos(i * k * (xs - phase0)) for i in range(1, 7))
        slide = ("" if STATIC else
                 f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{n(L)} 0" '
                 f'dur="{T}s" repeatCount="indefinite"/>')
        back = ("" if STATIC else
                f'<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="{n(-L)} 0" '
                f'dur="{T}s" repeatCount="indefinite"/>')
        out.append(f'<linearGradient id="p{sid()}" gradientUnits="userSpaceOnUse" x1="{n(x0)}" y1="0" '
                   f'x2="{n(x0+(x1-x0)*.42)}" y2="0"><stop stop-color="#fff"/>'
                   f'<stop offset="1" stop-color="#fff" stop-opacity="0"/>{back}</linearGradient>')
        strands = "".join(
            f'<use href="#t{sid()}" transform="matrix(1 0 0 {1-.13*j:.2f} {n(-3.5*j)} {n(yc*.13*j)})" '
            f'opacity="{.55-.075*j:.2f}" stroke-width="1.1"/>' for j in range(1, 7))
        out.append(f'<g fill="none" stroke="url(#p{sid()})" stroke-linecap="round">{slide}{strands}'
                   f'<path d="{smooth(xs, ys)}" stroke-width="12" opacity=".1"/>'
                   f'<path id="t{sid()}" d="{smooth(xs, ys)}" stroke-width="2.8"/></g>')
        # its six components, each fanned out to its own row
        for i, ((_, colour), y) in enumerate(zip(FIELDS, rows), 1):
            xs = np.linspace(x0 - 30, xe, max(22, int((xe - x0) / (L / i) * 9)))
            u = np.clip((xs - x0) / (x1 - x0), 0, 1)
            centre = yc + (y - yc) * (u ** 3 * (u * (6 * u - 15) + 10))
            env = amp * np.clip((xe - xs) / 70, 0, 1) ** .8
            frames = [smooth(xs, centre - env * np.cos(i * k * (xs - phase0) - 2 * np.pi * f / 12))
                      for f in range(13)]
            out.append(f'<linearGradient id="c{i}{sid()}" gradientUnits="userSpaceOnUse" x1="{n(x0-20)}" y1="0" '
                       f'x2="{n(x0+(x1-x0)*.5)}" y2="0"><stop stop-color="{colour}" stop-opacity="0"/>'
                       f'<stop offset="1" stop-color="{colour}"/></linearGradient>')
            threads = "".join(
                f'<use href="#w{i}{sid()}" transform="rotate({j*.75:.2f} {n(xe)} {n(y)})" '
                f'opacity="{.62-.13*abs(j):.2f}" stroke-width="1.1"/>' for j in (-4, -3, -2, -1, 1, 2, 3, 4))
            out.append(f'<g fill="none" stroke="url(#c{i}{sid()})" stroke-linecap="round">{threads}'
                       f'<use href="#w{i}{sid()}" stroke-width="9" opacity=".13"/>'
                       f'<path id="w{i}{sid()}" stroke-width="2.6" d="{frames[0]}">'
                       f'{anim("d", frames, round(T/i, 4))}</path></g>'
                       f'<circle cx="{n(xe)}" cy="{n(y)}" r="11" fill="{colour}" opacity=".2"/>'
                       f'<circle cx="{n(xe)}" cy="{n(y)}" r="5" fill="{colour}"/>')
        return "".join(out)

    labels = "".join(text(t, xe + 20, y + label_size * .36, label_size, 600, PAPER)
                     for (t, _), y in zip(FIELDS, rows))
    defs = (f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{NIGHT}"/>'
            f'<stop offset="1" stop-color="{DEEP}"/></linearGradient>'
            '<radialGradient id="glow"><stop stop-color="#d9fff4" stop-opacity=".30"/>'
            '<stop offset=".45" stop-color="#6fe0d0" stop-opacity=".10"/>'
            '<stop offset="1" stop-color="#6fe0d0" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="r"><rect width="{W}" height="{H}" rx="22"/></clipPath>')

    def framed():
        return (f'<g clip-path="url(#r)"><rect width="{W}" height="{H}" fill="url(#bg)"/>'
                f'<circle cx="{n(x0+30)}" cy="{yc}" r="{n(L*.72)}" fill="url(#glow)"/>{scene()}</g>')

    write(name, W, H, "Mohammed Hossam Soliman, Communications and Information Engineering, Zewail City",
          framed, lettering + labels, defs)


# ---------- field tiles ----------
TW, TH = 270, 246


def tile(name, colour, title, lines, scene):
    def framed():
        return (f'<g clip-path="url(#r)"><rect width="{TW}" height="{TH}" fill="{colour}"/>'
                f'{scene(colour)}</g>')
    over = text(title, 20, 194, 20, 700, INK, track=-.2)
    for i, line in enumerate(lines):
        over += text(line, 20, 214 + 17 * i, 13.5, 500, INK)
        assert text.width < TW - 36, (line, text.width)
    write(name, TW, TH, f"{title}: {' '.join(lines)}", framed, over,
          f'<clipPath id="r"><rect width="{TW}" height="{TH}" rx="20"/></clipPath>')


def forest(colour):
    lv = [[(135, 26)], [(75, 62), (195, 62)], [(44, 100), (106, 100), (164, 100), (226, 100)],
          [(29 + 30.3 * i, 142) for i in range(8)]]
    out = [f'<path d="{"".join(f"M{n(lv[d][i//2][0])} {lv[d][i//2][1]}L{n(p[0])} {p[1]}" for d in (0,1,2) for i, p in enumerate(lv[d+1]))}" '
           f'stroke="{INK}" stroke-width="2.5" fill="none"/>']
    picks = [5, 2, 6]
    for i, (x, y) in enumerate(lv[3]):
        hit = i in picks
        out.append(f'<rect x="{n(x-10)}" y="{y-10}" width="20" height="20" rx="6" fill="{INK}"/>')
        if hit:
            a = picks.index(i) / 3
            glow = anim("opacity", ["0", "0", "1", "1", "0", "0"], 9,
                        f'keyTimes="0;{a+.17:.3f};{a+.19:.3f};{a+.30:.3f};{a+.332:.3f};1"')
            if glow or i == 5:
                out.append(f'<rect x="{n(x-10)}" y="{y-10}" width="20" height="20" rx="6" fill="#fff" '
                           f'opacity="{1 if STATIC else 0}">{glow}</rect>')
    for row in lv[:3]:
        out += [f'<circle cx="{n(x)}" cy="{y}" r="9" fill="{colour}" stroke="{INK}" stroke-width="2.5"/>' for x, y in row]
    if not STATIC:
        for j, leaf in enumerate(picks):
            route = [lv[0][0], lv[1][leaf // 4], lv[2][leaf // 2], lv[3][leaf]]
            d = "M" + "L".join(f"{n(x)} {y}" for x, y in route)
            a = j / 3
            out.append(f'<circle r="6" fill="#fff" opacity="0"><animateMotion dur="9s" repeatCount="indefinite" path="{d}" '
                       f'calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{a+.02:.3f};{a+.18:.3f};1"/>'
                       + anim("opacity", ["0", "0", "1", "1", "0", "0"], 9,
                              f'keyTimes="0;{a+.005:.3f};{a+.02:.3f};{a+.18:.3f};{a+.19:.3f};1"') + "</circle>")
    return "".join(out)


def hand(colour):
    spread = [(0, 0), (-20, -14), (-37, -30), (-49, -43), (-60, -55), (-20, -62), (-27, -87), (-31, -102), (-34, -116),
              (0, -66), (0, -94), (0, -111), (0, -127), (18, -61), (24, -87), (27, -102), (30, -115),
              (34, -50), (45, -69), (51, -80), (56, -91)]
    peace = [(0, 0), (-20, -14), (-29, -32), (-16, -43), (0, -44), (-20, -62), (-31, -87), (-37, -103), (-42, -117),
             (0, -66), (6, -94), (10, -111), (14, -127), (18, -61), (21, -76), (18, -60), (15, -49),
             (34, -50), (38, -64), (33, -50), (28, -40)]
    P = [[(135 + 1.0 * x, 156 + 1.0 * y) for x, y in pose] for pose in (spread, peace)]
    order, times = [0, 0, 1, 1, 0], 'keyTimes="0;.35;.45;.88;1" calcMode="spline" keySplines="0 0 1 1;.4 0 .2 1;0 0 1 1;.4 0 .2 1"'
    chains = [[0, 1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]]
    line = lambda p, idx: "M" + "L".join(f"{n(p[i][0])} {n(p[i][1])}" for i in idx)
    out = [f'<path d="M36 40V22h18M216 22h18v18M234 134v18h-18M54 152H36v-18" fill="none" stroke="{INK}" stroke-width="3.5" '
           'stroke-linecap="round" stroke-linejoin="round"/>']
    palm = "M125 152L115 142L115 96L135 91L153 96L168 107L160 138L146 152Z"
    skin = []
    for idx in chains[1:] + chains[:1]:
        fr = [line(p, idx) for p in P]
        out.append(f'<path d="{fr[0]}" fill="none" stroke="{mix(colour, INK, .12)}" stroke-width="23" stroke-linecap="round" stroke-linejoin="round">'
                   f'{anim("d", [fr[i] for i in order], 6, times)}</path>')
        skin.append(f'<path d="{fr[0]}" fill="none" stroke="#fff" stroke-width="19" stroke-linecap="round" stroke-linejoin="round">'
                   f'{anim("d", [fr[i] for i in order], 6, times)}</path>')
    out.append(f'<path d="{palm}" fill="#fff" stroke="#fff" stroke-width="16" stroke-linejoin="round"/>' + "".join(skin))
    bones = lambda p: "".join(line(p, c) for c in [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [0, 17, 18, 19, 20], [5, 9, 13, 17]])
    fr = [bones(p) for p in P]
    out.append(f'<path d="{fr[0]}" fill="none" stroke="{INK}" stroke-width="2" stroke-linejoin="round">'
               f'{anim("d", [fr[i] for i in order], 6, times)}</path>')
    for i in range(21):
        a, b = P[0][i], P[1][i]
        mv = "" if a == b else (anim("cx", [n((a, b)[o][0]) for o in order], 6, times) +
                                anim("cy", [n((a, b)[o][1]) for o in order], 6, times))
        out.append(f'<circle cx="{n(a[0])}" cy="{n(a[1])}" r="3.6" fill="{INK}">{mv}</circle>')
    return "".join(out)


def solid(colour):
    """An icosahedron about its five-fold axis, so a 72 degree turn loops."""
    z, r = 1 / np.sqrt(5), 2 / np.sqrt(5)
    ring = lambda off, h: [(r * np.cos(np.radians(72 * i + off)), h, r * np.sin(np.radians(72 * i + off))) for i in range(5)]
    V = np.array([(0, 1, 0)] + ring(0, z) + ring(36, -z) + [(0, -1, 0)])
    F = []
    for i in range(5):
        j = (i + 1) % 5
        F += [(0, 1 + i, 1 + j), (1 + i, 6 + i, 1 + j), (6 + i, 6 + j, 1 + j), (11, 6 + i, 6 + j)]
    light = np.array([-.55, .7, .62]); light /= np.linalg.norm(light)
    t = np.radians(24); c, s = np.radians(-14), 0
    tilt = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    roll = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    K = 16
    out = ['<ellipse cx="146" cy="153" rx="62" ry="8" fill="#0b2125" opacity=".28"/>']
    for f in F:
        pts, fills, vis = [], [], []
        for q in range(K + 1):
            a = np.radians(72 * q / K)
            R = roll @ tilt @ np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            p = (R @ V[list(f)].T).T
            nrm = np.cross(p[1] - p[0], p[2] - p[0])
            if nrm @ p.mean(0) < 0:
                nrm = -nrm
            nrm /= np.linalg.norm(nrm)
            lum = max(0, nrm @ light)
            fills.append(mix("#1d3d1c", "#8fb52b", lum / .55) if lum < .55 else mix("#8fb52b", "#fdffe9", (lum - .55) / .43))
            pts.append(" ".join(f"{n(135+66*x)},{n(82-66*y)}" for x, y, _ in p))
            vis.append("1" if nrm[2] > 0 else "0")
        if "1" not in vis or (STATIC and vis[0] == "0"):
            continue
        out.append(f'<polygon points="{pts[0]}" fill="{fills[0]}" stroke="{fills[0]}" stroke-width=".8" stroke-linejoin="round" opacity="{vis[0]}">'
                   + anim("points", pts, 5) + anim("fill", fills, 5)
                   + (anim("opacity", vis[:-1], 5, 'calcMode="discrete"') if "0" in vis else "") + "</polygon>")
    return "".join(out)


def ecg(colour):
    rng = np.random.default_rng(7)
    g = lambda x, m, w, a: a * np.exp(-((x - m) / w) ** 2)
    x = np.arange(-4, 276, 1.5)
    b = (x + 12) % 94
    y = g(b, 22, 6, 9) + g(b, 39, 2.2, -11) + g(b, 45, 3, 82) + g(b, 51, 2.4, -20) + g(b, 73, 8, 15)
    noisy = y + rng.normal(0, 6.5, x.size) + 5 * np.sin(x * 1.05)
    d = lambda v: "M" + "L".join(f"{n(a)} {n(112-c)}" for a, c in zip(x, v))
    sid = "s" if STATIC else "m"
    e = 'calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1"'
    grid = "".join(f"M{i} 0V166" for i in range(18, 270, 18)) + "".join(f"M0 {i}H270" for i in range(14, 166, 18))
    return (f'<path d="{grid}" stroke="{INK}" stroke-width="1" opacity=".13"/>'
            f'<clipPath id="a{sid}"><rect width="150" height="170">{anim("width", ["34", "236", "34"], 9, e)}</rect></clipPath>'
            f'<clipPath id="b{sid}"><rect x="150" width="270" height="170">{anim("x", ["34", "236", "34"], 9, e)}</rect></clipPath>'
            f'<path clip-path="url(#b{sid})" d="{d(noisy)}" fill="none" stroke="{INK}" stroke-width="1.4" stroke-linejoin="round" opacity=".75"/>'
            f'<path clip-path="url(#a{sid})" d="{d(y)}" fill="none" stroke="#fff" stroke-width="4.5" stroke-linejoin="round" stroke-linecap="round"/>'
            f'<g transform="translate(150 0)">'
            + ("" if STATIC else f'<animateTransform attributeName="transform" type="translate" values="34 0;236 0;34 0" dur="9s" repeatCount="indefinite" {e}/>')
            + f'<path d="M0 0V166" stroke="{INK}" stroke-width="3"/><circle cy="152" r="9" fill="{INK}"/>'
              '<path d="M-3.5 152h7" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/></g>')


def ripple(colour):
    rows, K = 14, 10
    out = []
    u = np.linspace(-1.8, 1.8, 49)
    for r in range(rows):
        v = r / (rows - 1)
        persp = .62 + .5 * v
        base = 44 + 112 * v ** 1.15
        rad = np.hypot(u * 1.15, (v - .47) * 2.1)
        fr = []
        for f in range(K + 1):
            h = 27 * np.cos(9.5 * rad - 2 * np.pi * f / K) * np.exp(-1.9 * rad) * persp
            fr.append("M" + "L".join(f"{n(135+128*a*persp)} {n(base-c)}" for a, c in zip(u, h)))
        shade = mix(mix(colour, "#ffffff", .5), mix(colour, "#0f4f9e", .55), v)
        close = "V190H-60Z"
        out.append(f'<path d="{fr[0]}{close}" fill="{shade}" stroke="#fff" stroke-width="1.7" stroke-linejoin="round">'
                   f'{anim("d", [a + close for a in fr], 3.6)}</path>')
    return "".join(out) + f'<path d="M0 166H270V246H0Z" fill="{colour}"/>'


def pipeline(colour):
    out, cw, rh = [], 26.5, 25
    x0, y0 = 16, 27
    cycles, step = 9, .75
    total = (cycles + 2) * step
    if not STATIC:
        xs = [n(x0 + cw * c) for c in range(cycles)] + [n(x0 + cw * (cycles - 1))] * 2
        out.append(f'<rect x="{x0}" y="17" width="{cw-2}" height="{rh*5+18}" rx="8" fill="#fff" opacity=".55">'
                   + anim("x", xs, total, 'calcMode="discrete"') + "</rect>")
    for i in range(5):
        for s, ch in enumerate("FDEMW"):
            x, y, c = x0 + cw * (i + s), y0 + rh * i, i + s
            box = f'x="{n(x)}" y="{n(y)}" width="{n(cw-2.5)}" height="{rh-3}" rx="6"'
            out.append(f'<rect {box} fill="none" stroke="{INK}" stroke-width="1.6" opacity=".45"/>')
            on = ["1" if q >= c else "0" for q in range(cycles + 2)]
            out.append(f'<g opacity="{1}"><rect {box} fill="{INK}"/>'
                       + text(ch, x + (cw - 2.5) / 2, y + 16, 13, 700, [PAPER, AMBER, CORAL, AQUA, LIME][s], "middle")
                       + (anim("opacity", on, total, 'calcMode="discrete"') if c else "") + "</g>")
    return "".join(out)


# ---------- app icons ----------
IW, IH = 132, 142


def squircle(cx, cy, r, p=5):
    t = np.linspace(0, 2 * np.pi, 73)[:-1]
    f = lambda v: np.sign(v) * np.abs(v) ** (2 / p) * r
    return "M" + "L".join(f"{cx+a:.2f} {cy+b:.2f}" for a, b in zip(f(np.cos(t)), f(np.sin(t)))) + "Z"


def app(name, label, top, bottom, mark):
    sq = squircle(66, 57, 39)
    defs = (f'<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>'
            '<linearGradient id="e" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".75"/>'
            '<stop offset=".45" stop-color="#fff" stop-opacity=".08"/><stop offset="1" stop-color="#000" stop-opacity=".22"/></linearGradient>'
            f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{NIGHT}"/><stop offset="1" stop-color="{DEEP}"/></linearGradient>'
            f'<radialGradient id="h"><stop stop-color="{top}" stop-opacity=".42"/><stop offset="1" stop-color="{top}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="q"><path d="{sq}"/></clipPath><clipPath id="r"><rect width="{IW}" height="{IH}" rx="20"/></clipPath>')

    def scene():
        return (f'<g clip-path="url(#r)"><rect width="{IW}" height="{IH}" fill="url(#bg)"/>'
                f'<circle cx="66" cy="62" r="66" fill="url(#h)"/></g>'
                f'<path d="{sq}" transform="translate(0 4)" fill="#000" opacity=".35"/>'
                f'<path d="{sq}" fill="url(#g)"/><g clip-path="url(#q)">{mark()}</g>'
                f'<path d="{squircle(66, 57, 38.3)}" fill="none" stroke="url(#e)" stroke-width="1.4"/>')
    write(name, IW, IH, label, scene, text(label, 66, 123, 14.5, 600, PAPER, "middle"), defs)


def gmail():
    return ('<g transform="translate(66 57) scale(.6) translate(-96 -75)">'
            '<path fill="#4285f4" d="M58 108h14V74L52 59v43c0 3.32 2.69 6 6 6"/><path fill="#34a853" d="M120 108h14c3.32 0 6-2.69 6-6V59l-20 15"/>'
            '<path fill="#fbbc04" d="M120 48v26l20-15v-8c0-7.42-8.47-11.65-14.4-7.2"/><path fill="#ea4335" d="M72 74V48l24 18 24-18v26L96 92"/>'
            '<path fill="#c5221f" d="M52 51v8l20 15V48l-5.6-4.2c-5.94-4.45-14.4-.22-14.4 7.2"/></g>')


def linkedin():
    return ('<path fill="#fff" transform="translate(66 57) scale(2.35) translate(-11.9 -12.1)" d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 '
            '1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 1 1 0-4.128 '
            '2.062 2.062 0 0 1 0 4.128zM7.119 20.452H3.555V9h3.564v11.452z"/>')


def orcid():
    return ('<path fill="#fff" fill-rule="evenodd" transform="translate(66 57) scale(3.25) translate(-12.7 -10.9)" d="M7.369 4.378c.525 0 .947.431.947.947s-.422.947-.947.947'
            'a.95.95 0 0 1-.947-.947c0-.525.422-.947.947-.947zm-.722 3.038h1.444v10.041H6.647V7.416zm3.562 0h3.9c3.712 0 5.344 2.653 5.344 5.025 0 2.578-2.016 5.025-5.325 '
            '5.025h-3.919V7.416zm1.444 1.303v7.444h2.297c3.272 0 4.022-2.484 4.022-3.722 0-2.016-1.284-3.722-4.097-3.722h-2.222z"/>')


def hugging():
    ink = "#3a3b45"
    blink = anim("ry", ["3.6", "3.6", ".5", "3.6", "3.6"], 5, 'keyTimes="0;.9;.93;.96;1"')
    hug = "" if STATIC else ('<animateTransform attributeName="transform" type="rotate" values="0 {0} 88;0 {0} 88;{1} {0} 88;0 {0} 88" '
                             'keyTimes="0;.55;.7;1" dur="5s" repeatCount="indefinite" calcMode="spline" keySplines="0 0 1 1;.4 0 .2 1;.4 0 .2 1"/>')
    # one open hand, mirrored for the other side
    palm = ('<path d="M41 86c-6-3-11-9-14-14-1.6-3 1.6-5.400 4-3l5 5-5-9c-1.700-3.300 2.400-5.700 4.400-2.700l5.600 8.400-3-9c-1-3.500 3.500-5 5-1.700l4.500 10.500c.6-3 1.500-6 3.500-7 '
            '2.400-1 4 1 3.500 4-.6 4-.5 7-1.500 11-1.500 6-6 9.500-12 7.500z" fill="#ffd21e" stroke="#f0900a" stroke-width="2.200" stroke-linejoin="round"/>')
    return (f'<circle cx="66" cy="55" r="27" fill="#ffd21e" stroke="#f0900a" stroke-width="2.600"/>'
            f'<ellipse cx="56.500" cy="49" rx="3.200" ry="3.600" fill="{ink}">{blink}</ellipse><ellipse cx="75.500" cy="49" rx="3.200" ry="3.600" fill="{ink}">{blink}</ellipse>'
            f'<path d="M55 58.500c2 1.700 6.500 2.500 11 2.500s9-.8 11-2.500c1.200 7-4 13-11 13s-12.200-6-11-13z" fill="{ink}"/>'
            '<path d="M60 69c1.500-2.800 4-3.600 6-3.600s4.500.8 6 3.600c-1.600 1.600-3.800 2.500-6 2.500s-4.400-.9-6-2.500z" fill="#ff5a4d"/>'
            f'<g>{hug.format(40, 7)}{palm}</g>'
            f'<g transform="matrix(-1 0 0 1 132 0)"><g>{hug.format(40, 7)}{palm}</g></g>')


def kaggle():
    return ('<path d="M54.500 33v47M78.500 46.500L56 66.500M64 59.500L79.500 80" fill="none" stroke="#0a6f9c" stroke-width="8.500" opacity=".35" transform="translate(0 2.500)"/>'
            '<path d="M54.500 33v47M78.500 46.500L56 66.500M64 59.500L79.500 80" fill="none" stroke="#fff" stroke-width="8.500"/>')


if __name__ == "__main__":
    who = lambda x, y, s, gap: (text("Mohammed", x, y, s, 700, PAPER, track=-s * .022)
                                + text("Hossam Soliman", x, y + gap, s, 700, PAPER, track=-s * .022))
    hero("hero.svg", 880, 480, 366, [66 + 69.5 * i for i in range(6)], 322, 540, 634, 330, 15.5,
         text("Hi, I'm", 40, 66, 22, 500, MUTED) + who(38, 119, 50, 53)
         + text("Communications and Information", 40, 209, 17, 500, MUTED)
         + text("Engineering at Zewail City", 40, 232, 17, 500, MUTED), 16)
    hero("hero-mobile.svg", 440, 640, 430, [270 + 62 * i for i in range(6)], 72, 170, 206, 190, 12.5,
         text("Hi, I'm", 28, 58, 20, 500, MUTED) + who(26, 108, 49, 52)
         + text("Communications and Information", 28, 194, 18, 500, MUTED)
         + text("Engineering at Zewail City", 28, 218, 18, 500, MUTED), 15.5)

    tile("field-ai.svg", CORAL, "Machine learning", ["Building models that learn", "patterns and make predictions"], forest)
    tile("field-vision.svg", AMBER, "Computer vision", ["Teaching machines to see,", "track and understand scenes"], hand)
    tile("field-graphics.svg", LIME, "Computer graphics", ["3D scenes, rendering and the", "geometry that drives them"], solid)
    tile("field-dsp.svg", AQUA, "Signal processing", ["Filtering, analyzing and shaping", "audio and sensor signals"], ecg)
    tile("field-math.svg", SKY, "Applied mathematics", ["Modeling real-world systems with", "equations and simulation"], ripple)
    tile("field-arch.svg", PINK, "Computer architecture", ["Designing digital hardware, from", "logic gates to processors"], pipeline)

    app("app-email.svg", "Email", "#ffffff", "#dfe7ea", gmail)
    app("app-linkedin.svg", "LinkedIn", "#2a8df0", "#0a57ab", linkedin)
    app("app-orcid.svg", "ORCID", "#bfe34f", "#86b01e", orcid)
    app("app-huggingface.svg", "Hugging Face", "#fffbe8", "#ffe59a", hugging)
    app("app-kaggle.svg", "Kaggle", "#4fd0ff", "#0fa3e6", kaggle)
