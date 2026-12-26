"""Builds every image in assets/. Run: python assets/source/build.py

A laser-scanned lighthouse of Alexandria over a digital sea, with line-work
panels and icons. Colours come from the profile picture: midnight navy, white
marble, stone grey and cool blue light. Needs numpy, pillow and fonttools, plus
Bahnschrift and Times from Windows. Lettering becomes outlines. Motion is CSS
inside each SVG and stops for people who prefer reduced motion.
"""
import base64
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

OUT = Path(__file__).parent.parent
FONTS = Path("C:/Windows/Fonts")
NIGHT, NAVY, DEEP = "#04061a", "#0a1038", "#141d57"
LINE, COOL, ICE, MARBLE, SAND, STONE = "#3d4c8c", "#8ea4ee", "#c3d0ff", "#f1ede6", "#e6cfa6", "#8f8e99"
CALM = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"


# ---------- lettering ----------
@lru_cache(None)
def font(name, weight):
    f = TTFont(FONTS / name)
    return instantiateVariableFont(f, {"wght": weight, "wdth": 100}) if "fvar" in f else f


def text(s, x, y, size, fill=MARBLE, weight=600, anchor="start", track=0.0, room=None, face="bahnschrift.ttf", extra=""):
    f = font(face, weight)
    cmap, glyphs, em = f.getBestCmap(), f.getGlyphSet(), f["head"].unitsPerEm
    names = [cmap[ord(c)] for c in s]
    wide = lambda z: sum(glyphs[g].width * z / em + track for g in names) - track
    while room and wide(size) > room:
        size -= .2
    k, width = size / em, wide(size)
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for g in names:
        glyphs[g].draw(TransformPen(pen, Transform(k, 0, 0, -k, x, y)))
        x += glyphs[g].width * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def svg(name, w, h, label, body, css=""):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
         f"<title>{label}</title><style>{css}{CALM}</style>{body}</svg>\n")
    (OUT / f"{name}.svg").write_text(s, encoding="utf-8", newline="\n")
    print(f"{name:18}{len(s)/1024:7.0f} KB")


rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)
hexa = lambda c: "#" + "".join(f"{int(round(v)):02x}" for v in np.clip(c, 0, 255))
mix = lambda a, b, t: hexa(rgb(a) + (rgb(b) - rgb(a)) * np.clip(t, 0, 1))
line = lambda pts: "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)


def stroke(d, c=COOL, w=1.6, fill="none", extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def glow(d, c=COOL, w=2):
    return stroke(d, c, w * 4.5, extra='opacity=".14"') + stroke(d, c, w)


def comet(d, delay, dur, c=MARBLE, w=2.4, length=.16, cls="k"):
    """A spark of light running along a path."""
    return (f'<path class="{cls}" pathLength="1" d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-dasharray="{length} 3" style="animation-duration:{dur}s;animation-delay:{delay-dur:.2f}s"/>')


COMET = ".k{stroke-dashoffset:.2;animation:k linear infinite}@keyframes k{0%{stroke-dashoffset:.2}45%,100%{stroke-dashoffset:-1.01}}"


# ---------- the scan: points on the lighthouse, lit like the statue ----------
def lighthouse(seed=4):
    """Point cloud in model units, foot at y = 0, fire at y = 208: x, y, depth, brightness, warmth."""
    rng = np.random.default_rng(seed)
    sun, sky = np.array([-.62, .32, .72]), np.array([.93, .05, .3])
    turn = np.radians(-28)
    cloud = []

    def add(p, nrm, gain=1.0):
        c, s = np.cos(turn), np.sin(turn)
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        p, nrm = p @ R.T, nrm @ R.T
        keep = nrm[:, 2] > .02
        p, nrm, gain = p[keep], nrm[keep], np.broadcast_to(gain, keep.shape)[keep]
        warm, cool = np.clip(nrm @ sun, 0, 1), np.clip(nrm @ sky, 0, 1)
        cloud.append(np.column_stack([p, gain * (.16 + .95 * warm + .5 * cool), warm / (warm + cool + .05)]))

    def tier(sides, y0, y1, r0, r1, step, skip=None):
        for y in np.arange(y0, y1, step):
            r = r0 + (r1 - r0) * (y - y0) / (y1 - y0)
            if sides == 0:
                a = np.arange(0, 2 * np.pi, step * .62 / r) + rng.uniform(0, 1)
                p = np.column_stack([r * np.cos(a), np.full(a.size, y), r * np.sin(a)])
                add(p + rng.normal(0, .12, p.shape), np.column_stack([np.cos(a), 0 * a, np.sin(a)]))
                continue
            for k in range(sides):
                m = 2 * np.pi * (k + .5) / sides
                half = r * np.tan(np.pi / sides)
                u = np.arange(-half, half + .01, step * .62)
                if skip is not None:
                    u = u[~skip(u / half, y)]
                nr = np.array([np.cos(m), 0, np.sin(m)])
                p = nr * r + np.outer(u, [-np.sin(m), 0, np.cos(m)]) + [0, y, 0]
                edge = np.where(np.abs(np.abs(u) - half) < step * .7, 1.7, 1.0)
                add(p + rng.normal(0, .13, p.shape), np.tile(nr, (u.size, 1)), edge)

    def ledge(sides, y, r):
        for q in range(4):
            tier(sides, y + q * 1.1, y + q * 1.1 + .5, r, r, 1.0)

    wins = lambda u, y: (np.abs(np.abs(u) - .42) < .1) & (((y - 34) % 19) < 8) & (y > 34) | (np.abs(u) < .07) & (((y - 34) % 19) < 8) & (y > 34)
    door = lambda u, y: (np.abs(u) < .2) & (y < 24)
    tier(4, 0, 100, 33, 25, 1.55, lambda u, y: wins(u, y) | door(u, y))
    ledge(4, 100, 29)
    tier(8, 105, 152, 17.5, 15, 1.45, lambda u, y: (np.abs(u) < .28) & (((y - 113) % 18) < 9))
    ledge(8, 152, 19)
    tier(0, 157, 184, 10, 9, 1.35)
    ledge(0, 184, 13)
    for a in np.arange(0, 2 * np.pi, np.pi / 4):  # lantern posts and dome
        y = np.arange(188, 204, 1.0)
        p = np.column_stack([9 * np.cos(a) + 0 * y, y, 9 * np.sin(a) + 0 * y])
        add(p, np.tile([np.cos(a), 0, np.sin(a)], (y.size, 1)), 1.2)
    for e in np.arange(0, np.pi / 2, .12):
        a = np.arange(0, 2 * np.pi, .11 / max(np.cos(e), .12))
        nr = np.column_stack([np.cos(a) * np.cos(e), 0 * a + np.sin(e), np.sin(a) * np.cos(e)])
        add(nr * 11 + [0, 204, 0], nr, 1.1)
    # rock it stands on
    a, r = rng.uniform(0, 2 * np.pi, 5200), 34 + 60 * rng.random(5200) ** .8
    h = -1 - 15 * ((r - 34) / 60) ** 1.4 + 2.2 * np.sin(a * 5 + r * .2) + 1.4 * np.sin(a * 11)
    nr = np.column_stack([np.cos(a) * .6, 0 * a + .8, np.sin(a) * .6])
    p = np.column_stack([1.25 * r * np.cos(a), h, r * np.sin(a) * .55])
    add(p, nr, 1.15)
    return np.vstack(cloud)


def render(points, scale, w, h, ox, oy, S=2):
    """Splat the points into a transparent picture; (ox, oy) is where the foot goes."""
    x = (ox + points[:, 0] * scale) * S
    y = (oy - points[:, 1] * scale + points[:, 2] * scale * .12) * S
    col = np.array([rgb("#93a8f2") + (rgb("#fff6e6") - rgb("#93a8f2")) * t for t in points[:, 4]])
    lum = np.zeros((h * S, w * S))
    acc = np.zeros((h * S, w * S, 3))
    rad = .72 * scale ** .5 * S / 2
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            ix, iy = np.floor(x).astype(int) + dx, np.floor(y).astype(int) + dy
            k = np.exp(-((ix + .5 - x) ** 2 + (iy + .5 - y) ** 2) / (2 * rad ** 2)) * points[:, 3]
            ok = (ix >= 0) & (iy >= 0) & (ix < w * S) & (iy < h * S)
            np.add.at(lum, (iy[ok], ix[ok]), k[ok])
            np.add.at(acc, (iy[ok], ix[ok]), k[ok, None] * col[ok])
    out = np.dstack([acc / np.maximum(lum, 1e-6)[..., None], np.clip(lum, 0, 1) * 255])
    buf = io.BytesIO()
    Image.fromarray(np.clip(out, 0, 255).astype("uint8"), "RGBA").save(buf, "WEBP", quality=70, method=5)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


# ---------- banner ----------
def sea(W, H, top, r, rows):
    """One dotted swell; its shape repeats, so sliding it by one repeat never jumps."""
    t = r / (rows - 1)
    y0, P, amp = top + 5 + (H - top - 8) * t ** 1.45, 150 + 210 * t, 1.6 + 9 * t
    x = np.arange(-P, W + 12, 7 + 5 * t)
    a = 2 * np.pi * x / P
    y = y0 - amp * (np.sin(a + r * 1.9) + .45 * np.sin(2 * a + r * 2.7) + .22 * np.sin(3 * a + r))
    c = mix("#4a5db0", MARBLE, t ** 1.2 * .9)
    d = line(zip(x, y))
    return (f'<g class="w" style="--p:{P:.0f}px;animation-duration:{9+5*(1-t)+r%3:.1f}s"><path d="{d}V{H+20}H{-P:.0f}Z" fill="{mix("#070b28", "#0b1242", t)}" opacity=".93"/>'
            f'<path d="{d}" fill="none" stroke="{mix(LINE, COOL, t)}" stroke-width=".7" opacity=".55"/>'
            f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{1.5+1.5*t:.1f}" stroke-linecap="round" stroke-dasharray="0 {5+4*t:.1f}"/></g>')


def banner(name, W, H, top, foot, scale, nodes, links, name_at, size, sub, room):
    fx, fy = foot[0], foot[1] - 197 * scale
    rng = np.random.default_rng(8)
    css = (COMET + ".w{animation:w linear infinite}@keyframes w{to{transform:translateX(var(--p))}}"
           f".r{{transform-origin:{fx}px {fy:.0f}px;animation:r 9s ease-in-out infinite}}@keyframes r{{0%,100%{{transform:scaleX(1);opacity:.7}}16%{{opacity:.55}}25%{{transform:scaleX(.1);opacity:0}}34%{{opacity:.55}}50%{{transform:scaleX(-1);opacity:.7}}66%{{opacity:.55}}75%{{transform:scaleX(-.1);opacity:0}}84%{{opacity:.55}}}}"
           f".a{{transform-origin:{fx}px {fy:.0f}px;transform:scale(.6);opacity:.35;animation:a 4.8s linear infinite}}@keyframes a{{0%{{transform:scale(.06);opacity:0}}8%{{opacity:.8}}100%{{transform:scale(1);opacity:0}}}}"
           f".v{{transform:translateY({fy-40:.0f}px);animation:v 6s ease-in-out infinite alternate}}@keyframes v{{from{{transform:translateY({fy-50:.0f}px)}}to{{transform:translateY({foot[1]+10:.0f}px)}}}}"
           ".n{transform-box:fill-box;transform-origin:center;animation:n 3.4s ease-in-out infinite}@keyframes n{0%,100%{transform:scale(1);opacity:.35}50%{transform:scale(1.7);opacity:.1}}"
           ".f{animation:f 2.4s ease-in-out infinite}@keyframes f{0%,100%{opacity:.75}50%{opacity:1}}")
    shot = render(lighthouse(), scale, W, H, foot[0], foot[1])
    pic = f'<image width="{W}" height="{H}" href="{shot}" id="tower"/>'
    o = (f'<defs><linearGradient id="bg" x1="0" y1="0" x2=".7" y2="1"><stop stop-color="{NIGHT}"/><stop offset=".6" stop-color="#080d30"/><stop offset="1" stop-color="#111a50"/></linearGradient>'
         f'<radialGradient id="h"><stop stop-color="#fff"/><stop offset=".2" stop-color="#e4eaff" stop-opacity=".75"/><stop offset="1" stop-color="{COOL}" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="air"><stop stop-color="#4a62cf" stop-opacity=".42"/><stop offset="1" stop-color="#4a62cf" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="beam" gradientUnits="userSpaceOnUse" x1="{fx}" y1="0" x2="{fx-W*.6:.0f}" y2="0"><stop stop-color="#dfe6ff" stop-opacity=".7"/><stop offset="1" stop-color="{COOL}" stop-opacity="0"/></linearGradient>'
         f'<linearGradient id="face" gradientUnits="userSpaceOnUse" x1="{name_at[0]}" y1="0" x2="{name_at[0]+room}" y2="0"><stop stop-color="#fffaf1"/><stop offset=".55" stop-color="#e4e1e2"/><stop offset="1" stop-color="#a9b8f2"/></linearGradient>'
         f'<linearGradient id="band" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
         f'<mask id="scan"><rect class="v" x="{foot[0]-150*scale:.0f}" width="{300*scale:.0f}" height="46" fill="url(#band)"/></mask>'
         f'<clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs><g clip-path="url(#card)"><rect width="{W}" height="{H}" fill="url(#bg)"/>'
         f'<circle cx="{fx}" cy="{fy:.0f}" r="{W*.42 if W > 600 else W*.6:.0f}" fill="url(#air)"/>')
    # faint survey grid and stars
    o += f'<path d="{"".join(f"M{x} 0V{top}" for x in range(40, W, 40))}{"".join(f"M0 {y}H{W}" for y in range(24, top, 40))}" stroke="{LINE}" stroke-width=".6" opacity=".22"/>'
    o += "".join(f'<circle cx="{rng.uniform(0, W):.0f}" cy="{rng.uniform(0, top-30):.0f}" r="{rng.uniform(.5, 1.2):.1f}" fill="{ICE}" opacity="{rng.uniform(.3, .8):.1f}"/>' for _ in range(70))
    big = max(W, H) * .36
    o += "".join(f'<circle class="a" cx="{fx}" cy="{fy:.0f}" r="{big:.0f}" fill="none" stroke="{COOL}" stroke-width="1.600" style="animation-delay:{-i*1.2:.1f}s"/>' for i in range(4))
    spot = lambda i: (fx, fy) if i < 0 else nodes[i]
    for j, (a, b) in enumerate(links):
        d = line([spot(a), spot(b)])
        o += stroke(d, COOL, .9, extra='opacity=".55"') + comet(d, (j * .83) % 3.2, 3.2, "#fff", 2, .14)
    for i, (x, y) in enumerate(nodes):
        o += f'<circle class="n" cx="{x}" cy="{y}" r="9" fill="{COOL}" opacity=".35" style="animation-delay:{-i*.5:.1f}s"/><circle cx="{x}" cy="{y}" r="4.200" fill="{NAVY}" stroke="{MARBLE}" stroke-width="1.500"/><circle cx="{x}" cy="{y}" r="1.500" fill="#fff"/>'
    e = W * .6
    o += (f'<g class="r"><path d="M{fx} {fy-2:.0f}L{fx-e:.0f} {fy-48:.0f}V{fy+48:.0f}L{fx} {fy+2:.0f}Z" fill="url(#beam)"/><path transform="matrix(-1 0 0 1 {2*fx} 0)" d="M{fx} {fy-2:.0f}L{fx-e:.0f} {fy-48:.0f}V{fy+48:.0f}L{fx} {fy+2:.0f}Z" fill="url(#beam)"/></g>')
    rows = 15
    o += "".join(sea(W, H, top, r, rows) for r in range(4))
    o += f'<g opacity=".9">{pic}</g><g mask="url(#scan)"><use href="#tower"/><use href="#tower"/><use href="#tower"/></g>'
    o += (f'<g class="v"><path d="M{foot[0]-62*scale:.0f} 23H{foot[0]+62*scale:.0f}" stroke="{ICE}" stroke-width="1.200" opacity=".9"/>'
          f'<path d="M{foot[0]-62*scale:.0f} 17V29M{foot[0]+62*scale:.0f} 17V29" stroke="{ICE}" stroke-width="1.600"/></g>')
    o += f'<circle class="f" cx="{fx}" cy="{fy:.0f}" r="{30*scale:.0f}" fill="url(#h)"/>'
    o += "".join(sea(W, H, top, r, rows) for r in range(4, rows))
    x, y = name_at
    o += text("Hi, I'm", x + 1, y, sub * 1.2, ICE, 400)
    o += text("Mohammed", x, y + size * 1.08, size, "url(#face)", 700, track=-.4, room=room) + text("Hossam Soliman", x, y + size * 2.1, size, "url(#face)", 700, track=-.4, room=room)
    o += "".join(text(l, x + 1, y + size * 2.1 + sub * (1.9 + 1.35 * i), sub, "#b9c3ea", 400) for i, l in enumerate(("Communications and Information", "Engineering at Zewail City")))
    o += f'</g><rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="13.500" fill="none" stroke="{COOL}" stroke-width="1.500" opacity=".45"/>'
    svg(name, W, H, "Mohammed Hossam Soliman, Communications and Information Engineering, Zewail City", o, css)


# ---------- panels, 270 x 254, picture in the top 172 ----------
PW, PH, TH = 270, 172, 246
LAYERS = [[(42, y) for y in (46, 88, 130)], [(104, y) for y in (28, 68, 108, 148)], [(166, y) for y in (28, 68, 108, 148)], [(228, y) for y in (64, 112)]]
BALL = f'<radialGradient id="b" cx=".35" cy=".3" r=".8"><stop stop-color="#fff"/><stop offset=".5" stop-color="{MARBLE}"/><stop offset="1" stop-color="#7f8dc4"/></radialGradient>'
HALO = f'<radialGradient id="h"><stop stop-color="#fff" stop-opacity=".95"/><stop offset=".45" stop-color="{COOL}" stop-opacity=".6"/><stop offset="1" stop-color="{COOL}" stop-opacity="0"/></radialGradient>'


def network():
    css = COMET + ".n{opacity:0;animation:n 3.2s ease-out infinite}@keyframes n{0%{opacity:0}5%{opacity:1}30%,100%{opacity:0}}"
    rng = np.random.default_rng(2)
    o = "<defs>" + BALL + HALO + "</defs>"
    o += "".join(stroke(line([p, q]), COOL, .6 + 1.3 * rng.random(), extra=f'opacity="{.25+.45*rng.random():.2f}"') for a, b in zip(LAYERS, LAYERS[1:]) for p in a for q in b)
    for a, pairs in enumerate((((0, 1), (0, 0), (1, 1), (1, 2), (2, 3), (2, 2)), ((0, 1), (1, 1), (1, 0), (2, 2), (2, 1), (3, 3)), ((0, 0), (1, 0), (2, 0), (3, 1)))):
        o += "".join(comet(line([LAYERS[a][i], LAYERS[a + 1][j]]), .15 + a * .75, 3.2, "#fff", 2.6, .2, "k") for i, j in pairs)
    for a, layer in enumerate(LAYERS):
        for x, y in layer:
            o += f'<circle class="n" cx="{x}" cy="{y}" r="24" fill="url(#h)" style="animation-delay:{a*.8+.05-3.2:.2f}s"/><circle cx="{x}" cy="{y}" r="9.500" fill="url(#b)"/><circle cx="{x}" cy="{y}" r="13" fill="none" stroke="{(SAND, COOL, COOL, SAND)[a]}" stroke-width="1.300" opacity=".8"/>'
    return css, o


def detection():
    css = (".x{stroke-dashoffset:0;animation:x 6s ease-in-out infinite}@keyframes x{0%,8%{stroke-dashoffset:1}26%,84%{stroke-dashoffset:0;opacity:1}92%,100%{stroke-dashoffset:0;opacity:0}}"
           ".l{animation:l 6s linear infinite}@keyframes l{0%,24%{opacity:0}28%,84%{opacity:1}92%,100%{opacity:0}}"
           ".s{opacity:0;animation:s 6s ease-in-out infinite}@keyframes s{0%{transform:translateY(0);opacity:1}24%{transform:translateY(136px);opacity:1}27%,97%{transform:translateY(136px);opacity:0}100%{transform:translateY(0);opacity:0}}")
    f = "#18225f"
    o = f'<path d="M0 134H270" stroke="{LINE}" stroke-width="1.200"/>'
    o += stroke("M98 138C118 136 116 108 103 103", MARBLE, 5) + stroke("M58 144C50 112 58 92 76 92C94 92 102 112 94 144Z", MARBLE, 2, f)
    o += stroke("M54 80L50 48L66 58C72 55 80 55 86 58L102 48L98 80C96 94 86 100 76 100C66 100 56 94 54 80Z", MARBLE, 2, f)
    o += "".join(f'<circle cx="{a}" cy="75" r="4.200" fill="{SAND}"/><circle cx="{a}" cy="75" r="1.700" fill="{NIGHT}"/>' for a in (67, 85)) + stroke("M73 84H79L76 88ZM76 88V91M69 92Q73 96 76 91Q79 96 83 92", MARBLE, 1.4)
    o += stroke("M62 84L44 81M62 87L45 90M90 84L108 81M90 87L107 90", MARBLE, 1, extra='opacity=".7"') + stroke("M68 144V126M84 144V126", MARBLE, 1.4)
    o += stroke("M140 126C138 108 146 104 158 102L172 82H212L228 102C240 104 244 110 243 126Z", MARBLE, 2, f) + stroke("M167 101L177 87H191V101ZM196 101V87H209L219 101Z", ICE, 1.4, "#2a3888") + stroke("M191 108H198M236 111H242", SAND, 2)
    o += "".join(f'<circle cx="{x}" cy="127" r="12" fill="{NIGHT}" stroke="{MARBLE}" stroke-width="2"/><circle cx="{x}" cy="127" r="5" fill="none" stroke="{ICE}" stroke-width="1.500"/>' for x in (165, 218))
    for (x0, y0, x1, y1), c, label, d in (((40, 41, 120, 151), SAND, "cat 98%", .2), ((130, 73, 252, 146), COOL, "car 95%", .5)):
        box = f"M{x0} {y0}H{x1}V{y1}H{x0}Z"
        o += f'<path class="x" pathLength="1" d="{box}" fill="{c}" fill-opacity=".07" stroke="{c}" stroke-width="1.300" stroke-dasharray="1 1" style="animation-delay:{d-6}s"/>'
        o += f'<g class="l" style="animation-delay:{d-6}s">' + stroke("".join(f"M{x+sx*13} {y}H{x}V{y+sy*13}" for x, sx in ((x0, 1), (x1, -1)) for y, sy in ((y0, 1), (y1, -1))), c, 3.2)
        o += f'<rect x="{x0-1.6}" y="{y0-19}" width="58" height="17" rx="2" fill="{c}"/>' + text(label, x0 + 27, y0 - 6.2, 12.6, NIGHT, 600, "middle", room=52) + "</g>"
    return css, o + f'<g class="s"><rect y="-2" width="270" height="22" fill="{COOL}" opacity=".2"/><rect y="20" width="270" height="1.600" fill="#fff"/></g>'


def torus(frame, frames, nu=20, nv=10):
    a = 2 * np.pi / nu * (np.arange(nu + 1) + frame / frames)
    b = 2 * np.pi / nv * (np.arange(nv + 1) + .5)
    t1, t2 = np.radians(58), np.radians(-20)
    X = np.array([[np.cos(t2), -np.sin(t2), 0], [np.sin(t2), np.cos(t2), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, np.cos(t1), -np.sin(t1)], [0, np.sin(t1), np.cos(t1)]])
    P = np.array([[X @ [(46 + 20 * np.cos(v)) * np.cos(u), (46 + 20 * np.cos(v)) * np.sin(u), 20 * np.sin(v)] for v in b] for u in a])
    faces = []
    for i in range(nu):
        for j in range(nv):
            q = P[[i, i + 1, i + 1, i], [j, j, j + 1, j + 1]]
            nr = np.cross(q[1] - q[0], q[3] - q[0]); nr /= np.linalg.norm(nr)
            if nr[2] <= 0:
                continue
            warm, cool = max(0, nr @ [-.6, .52, .6]), max(0, nr @ [.85, -.35, .4])
            col = rgb("#141b4c") + (rgb("#fdf6ea") - rgb("#141b4c")) * min(1, warm * 1.05) + (rgb("#6f86e0") - rgb("#141b4c")) * cool * .55 * (1 - warm)
            faces.append((q[:, 2].mean(), f'<path d="M{"L".join(f"{136+x:.1f} {80-y:.1f}" for x, y, _ in q)}Z" fill="{hexa(col)}"/>'))
    return "".join(f for _, f in sorted(faces, key=lambda f: f[0]))


def workspace():
    K = 14
    css = f".q{{opacity:0;animation:q 1.4s linear infinite}}@keyframes q{{0%,{100/K:.2f}%{{opacity:1}}{100/K+.01:.2f}%,100%{{opacity:0}}}}@media(prefers-reduced-motion:reduce){{.z{{opacity:1}}}}"
    o = '<g opacity=".75">' + "".join(stroke(f"M{135+a*20} 104L{135+a*62} 176", COOL, .9) for a in range(-9, 10)) + "".join(stroke(f"M0 {y}H270", COOL, .9) for y in (104, 110, 119, 132, 150)) + "</g>"
    o += f'<rect y="98" width="270" height="22" fill="url(#fog)"/><defs><linearGradient id="fog" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#0a1038"/><stop offset="1" stop-color="#0a1038" stop-opacity="0"/></linearGradient></defs>'
    o += '<ellipse cx="140" cy="146" rx="62" ry="9" fill="#02030f" opacity=".6"/>'
    o += "".join(f'<g class="q{" z" if i == 0 else ""}" stroke="{NAVY}" stroke-width=".5" style="animation-delay:{i*1.4/K-1.4:.2f}s">{torus(i, K)}</g>' for i in range(K))
    for d, c, t, x, y in (("M36 138L60 146", SAND, "x", 67, 151), ("M36 138V110", MARBLE, "y", 36, 105), ("M36 138L20 150", COOL, "z", 15, 160)):
        o += stroke(d, c, 2.4) + text(t, x, y, 12, c, 600, "middle")
    return css, o + f'<circle cx="36" cy="138" r="3" fill="{MARBLE}"/>'


def scope():
    css = ".w{animation:w 2.4s linear infinite}@keyframes w{to{transform:translateX(-90px)}}.b{transform-box:fill-box;transform-origin:50% 100%}"
    x = np.arange(0, 470, 3.0)
    y = 50 - 18 * np.sin(2 * np.pi * x / 90) - 9 * np.sin(6 * np.pi * x / 90)
    o = f'<defs><linearGradient id="e" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#33439a"/><stop offset=".6" stop-color="{COOL}"/><stop offset="1" stop-color="{MARBLE}"/></linearGradient></defs>'
    o += f'<path d="{"".join(f"M{a} 14V86" for a in range(18, 270, 18))}{"".join(f"M0 {b}H270" for b in range(14, 90, 18))}" stroke="{LINE}" stroke-width=".7" opacity=".6"/>'
    o += f'<g class="w">{glow(line(zip(x, y)), MARBLE, 2.2)}</g>' + stroke("M0 94H270", LINE, 1)
    rng = np.random.default_rng(5)
    env = [.3, .45, .62, .8, .95, .85, .66, .55, .7, .86, .74, .55, .42, .5, .36, .24, .18]
    for i, v in enumerate(env):
        lv = [np.clip(v * rng.uniform(.5, 1.2), .08, 1) for _ in range(5)]
        css += f".b{i}{{animation:b{i} {1.9+.19*(i%4):.2f}s ease-in-out infinite}}@keyframes b{i}{{" + "".join(f"{k*20}%{{transform:scaleY({q/v:.2f})}}" for k, q in enumerate(lv + lv[:1])) + "}"
        o += f'<rect class="b b{i}" x="{19+i*13.8:.1f}" y="{164-60*v:.1f}" width="9.500" height="{60*v:.1f}" rx="1.500" fill="url(#e)"/>'
    return css, o


def graph():
    css = COMET + ".u{animation:u 3.4s ease-in-out infinite alternate}@keyframes u{from{transform:translateY(-3px)}to{transform:translateY(4px)}}.i{animation:i 3.6s ease-in-out infinite}@keyframes i{0%,100%{opacity:.35}40%{opacity:.95}}"
    xs = np.linspace(28, 178, 70)
    f = lambda x: 122 - 74 * np.exp(-((x - 88) / 29) ** 2) - 18 * np.exp(-((x - 155) / 15) ** 2)
    o = f'<path d="{"".join(f"M{a} 22V140" for a in range(44, 190, 18))}{"".join(f"M26 {b}H186" for b in range(32, 140, 18))}" stroke="{LINE}" stroke-width=".7" opacity=".55"/>'
    o += "".join(f'<rect class="i" x="{x}" y="{f(x+5):.1f}" width="8.500" height="{140-f(x+5):.1f}" fill="{COOL}" opacity=".6" style="animation-delay:{i*.16-3.6:.2f}s"/>' for i, x in enumerate(range(44, 136, 10)))
    o += stroke("M26 18V140H190M21 26L26 17L31 26M182 135L191 140L182 145", MARBLE, 1.8)
    d = line(zip(xs, f(xs)))
    o += glow(d, SAND, 2.4) + comet(d, 0, 3.6, "#fff", 4, .1)
    for t, x, y, s, c, dl in (("∑", 231, 56, 40, MARBLE, 0), ("∫", 212, 112, 42, COOL, -1.3), ("π", 240, 132, 44, SAND, -2.5)):
        o += f'<g class="u" style="animation-delay:{dl}s">{text(t, x, y, s, c, 600, "middle", face="times.ttf")}</g>'
    return css, o


TRACES = [[(e(84), 58 + i * 15), (e(70 - 8 * abs(i - 2)), 58 + i * 15), (e(56 - 8 * abs(i - 2)), 58 + i * 15 + (i - 2) * 11), (e(26), 58 + i * 15 + (i - 2) * 11)] for e in (lambda v: v, lambda v: 270 - v) for i in range(5)]
TRACES += [[(105 + i * 15, e(48)), (105 + i * 15 + (i - 2) * 5, e(34)), (105 + i * 15 + (i - 2) * 5, e(20))] for e in (lambda v: v, lambda v: 176 - v) for i in range(5)]


def chip():
    css = COMET + ".g{animation:g 1.3s ease-in-out infinite alternate}@keyframes g{from{opacity:.25}to{opacity:.8}}"
    o = "<defs>" + HALO + f'<linearGradient id="d" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fbf7ef"/><stop offset=".55" stop-color="#cfcdd3"/><stop offset="1" stop-color="#8797d6"/></linearGradient></defs>'
    for i, t in enumerate(TRACES):
        o += stroke(line(t), COOL, 1.6, extra='opacity=".7"') + f'<circle cx="{t[-1][0]}" cy="{t[-1][1]}" r="3.600" fill="{NAVY}" stroke="{COOL}" stroke-width="1.600"/>'
        way = t[::-1] if i < 5 or 10 <= i < 15 else t
        o += comet(line(way), (i * .47) % 2.4, 2.4, "#fff", 2.8, .22)
    o += '<circle class="g" cx="135" cy="88" r="78" fill="url(#h)" opacity=".5"/>'
    o += "".join(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1" fill="{SAND}"/>' for i in range(5) for x, y, w, h in ((102.5 + i * 15, 44, 5, 9), (102.5 + i * 15, 123, 5, 9), (84, 55.5 + i * 15, 9, 5), (177, 55.5 + i * 15, 9, 5)))
    o += f'<rect x="92" y="50" width="86" height="76" rx="6" fill="url(#d)"/><rect x="100" y="58" width="70" height="60" rx="3" fill="{NIGHT}"/><rect x="104" y="62" width="62" height="52" rx="2" fill="none" stroke="{COOL}" stroke-width="1"/>'
    return css, o + text("CPU", 135, 97, 27, MARBLE, 700, "middle", 1)


FIELDS = {
    "field-ai": (network, "Machine learning", ["Building models that learn", "patterns and make predictions"]),
    "field-vision": (detection, "Computer vision", ["Teaching machines to see,", "track and understand scenes"]),
    "field-graphics": (workspace, "Computer graphics", ["3D scenes, rendering and the", "geometry that drives them"]),
    "field-dsp": (scope, "Signal processing", ["Filtering, analyzing and", "shaping audio and sensor signals"]),
    "field-math": (graph, "Applied mathematics", ["Modeling real-world systems", "with equations and simulation"]),
    "field-arch": (chip, "Computer architecture", ["Designing digital hardware,", "from logic gates to processors"]),
}


def panel(name, draw, title, lines):
    css, art = draw()
    o = (f'<defs><linearGradient id="bg" x1="0" y1="0" x2=".5" y2="1"><stop stop-color="{NIGHT}"/><stop offset="1" stop-color="#0f1748"/></linearGradient>'
         f'<linearGradient id="pl" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#f3efe8"/><stop offset=".6" stop-color="#d9d6d6"/><stop offset="1" stop-color="#aab4dc"/></linearGradient>'
         f'<clipPath id="cp"><rect width="{PW}" height="{TH}" rx="12"/></clipPath><clipPath id="pic"><rect width="{PW}" height="{PH}"/></clipPath></defs>'
         f'<g clip-path="url(#cp)"><rect width="{PW}" height="{TH}" fill="url(#bg)"/><g clip-path="url(#pic)">{art}</g><rect y="{PH}" width="{PW}" height="{TH-PH}" fill="url(#pl)"/></g>')
    o += text(title, 18, PH + 26, 20.5, "#0a1038", 700, room=234) + "".join(text(l, 18, PH + 44 + 16.5 * i, 14.2, "#2b3358", 400, room=236) for i, l in enumerate(lines))
    o += f'<rect x=".75" y=".75" width="{PW-1.5}" height="{TH-1.5}" rx="11.500" fill="none" stroke="{COOL}" stroke-width="1.500" opacity=".55"/>'
    svg(name, PW, TH, f"{title}: {' '.join(lines)}", o, css)


# ---------- app icons ----------
def icon(name, label, mark):
    css = (".o{transform-origin:66px 58px;animation:o 9s linear infinite}@keyframes o{to{transform:rotate(360deg)}}"
           ".h{animation:h 3.6s ease-in-out infinite alternate}@keyframes h{from{opacity:.45}to{opacity:.9}}")
    ticks = "".join(f'<path transform="rotate({a} 66 58)" d="M66 14.500V{18.5 if a % 45 else 21}" stroke="{COOL}" stroke-width="1.200" opacity="{.5 if a % 45 else 1}"/>' for a in range(0, 360, 9))
    o = (f'<defs><linearGradient id="bg" x1="0" y1="0" x2=".6" y2="1"><stop stop-color="{NIGHT}"/><stop offset="1" stop-color="#111a52"/></linearGradient>'
         f'<radialGradient id="h"><stop stop-color="{COOL}" stop-opacity=".55"/><stop offset="1" stop-color="{COOL}" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="m" gradientUnits="userSpaceOnUse" x1="40" y1="32" x2="92" y2="86"><stop stop-color="#fffaf0"/><stop offset=".55" stop-color="#e3e0e2"/><stop offset="1" stop-color="#9db0f5"/></linearGradient></defs>'
         f'<rect width="132" height="142" rx="12" fill="url(#bg)"/><circle class="h" cx="66" cy="58" r="52" fill="url(#h)"/>{ticks}'
         f'<circle cx="66" cy="58" r="34.500" fill="#0c1342" stroke="{COOL}" stroke-width="1.200"/>'
         f'<g class="o"><path d="M66 18.500A39.500 39.500 0 0 1 105.500 58" fill="none" stroke="{MARBLE}" stroke-width="2.400" stroke-linecap="round"/><circle cx="105.500" cy="58" r="2.800" fill="#fff"/><path d="M66 97.500A39.500 39.500 0 0 1 38 86" fill="none" stroke="{SAND}" stroke-width="2.400" stroke-linecap="round"/></g>'
         f'<g fill="url(#m)">{mark}</g>' + text(label, 66, 127, 15.5, MARBLE, 600, "middle", room=112)
         + f'<rect x=".75" y=".75" width="130.500" height="140.500" rx="11.500" fill="none" stroke="{COOL}" stroke-width="1.500" opacity=".5"/>')
    svg(name, 132, 142, label, o, css)


GMAIL = ('<path transform="translate(66 58) scale(1.72) translate(-12 -11.950)" d="M24 5.457v13.909c0 .904-.732 1.636-1.636 1.636h-3.819V11.730L12 16.640l-6.545-4.910v9.273H1.636'
         'A1.636 1.636 0 0 1 0 19.366V5.457c0-2.023 2.309-3.178 3.927-1.964L5.455 4.640 12 9.548l6.545-4.910 1.528-1.145C21.690 2.280 24 3.434 24 5.457z"/>')
LINKEDIN = ('<path transform="translate(66 57) scale(2) translate(-11.900 -12.100)" d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414'
            'v1.561h.046c.477-.9 1.637-1.850 3.370-1.850 3.601 0 4.267 2.370 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 1 1 0-4.128 2.062 2.062 0 0 1 0 4.128zM7.119 20.452H3.555V9h3.564v11.452z"/>')
ORCID = ('<path fill-rule="evenodd" stroke="url(#m)" stroke-width=".3" transform="translate(66 58) scale(2.800) translate(-12.700 -10.900)" d="M7.369 4.378c.525 0 .947.431.947.947s-.422.947-.947.947a.95.95 0 0 1-.947-.947'
         'c0-.525.422-.947.947-.947zm-.722 3.038h1.444v10.041H6.647V7.416zm3.562 0h3.900c3.712 0 5.344 2.653 5.344 5.025 0 2.578-2.016 5.025-5.325 5.025h-3.919V7.416zm1.444 1.303v7.444h2.297'
         'c3.272 0 4.022-2.484 4.022-3.722 0-2.016-1.284-3.722-4.097-3.722h-2.222z"/>')
KAGGLE = '<path transform="translate(-2 1)" d="M52 34H60V60L73.500 47H84.500L68.500 61.500L85.500 80H75L62.700 66.500L60 69V80H52Z"/>'
PALM = ("M41 86c-6-3-11-9-14-14-1.6-3 1.6-5.400 4-3l5 5-5-9c-1.700-3.300 2.400-5.700 4.400-2.700l5.600 8.400-3-9c-1-3.500 3.500-5 5-1.700l4.500 10.500c.6-3 1.500-6 3.500-7 2.400-1 4 1 3.500 4-.6 4-.5 7-1.500 11-1.500 6-6 9.500-12 7.500z")
HUG = ('<g transform="translate(66 57) scale(.74) translate(-66 -58)"><circle cx="66" cy="55" r="28"/><g fill="#0c1342"><circle cx="56" cy="49" r="4.200"/><circle cx="76" cy="49" r="4.200"/>'
       '<path d="M53 57c3 2 8 3 13 3s10-1 13-3c1 9-5 14-13 14s-14-5-13-14z"/></g>'
       f'<path transform="translate(-8 5)" d="{PALM}" stroke="#0c1342" stroke-width="2.600"/><path transform="matrix(-1 0 0 1 140 5)" d="{PALM}" stroke="#0c1342" stroke-width="2.600"/></g>')


if __name__ == "__main__":
    sky = [(500, 92), (560, 176), (770, 74), (826, 168), (752, 214), (508, 268)]
    banner("hero", 880, 480, 352, (648, 359), 1.38, sky, [(-1, 0), (-1, 2), (-1, 1), (2, 3), (3, 4), (-1, 4), (0, 1), (1, 5)], (48, 88), 60, 19, 408)
    small = [(80, 330), (150, 400), (392, 300), (398, 430), (60, 450)]
    banner("hero-mobile", 440, 680, 560, (280, 569), 1.26, small, [(-1, 0), (-1, 1), (-1, 2), (2, 3), (0, 4), (1, 4)], (32, 72), 56, 19.5, 376)
    for name, spec in FIELDS.items():
        panel(name, *spec)
    icon("app-email", "Email", GMAIL)
    icon("app-linkedin", "LinkedIn", LINKEDIN)
    icon("app-orcid", "ORCID", ORCID)
    icon("app-huggingface", "Hugging Face", HUG)
    icon("app-kaggle", "Kaggle", KAGGLE)
