"""Lays a picture in tesserae, and paints the statue the way antiquity did."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def ramp(v, stops):
    c = np.array([rgb(s) for s in stops])
    t = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(v, t, c[:, i]) for i in range(3)], -1)


# ---------- the statue ----------
def statue(scale):
    """RGB and mask of the bust, recoloured. Coordinates below are photo pixels (460 wide)."""
    K = 3
    photo = Image.open(HERE / "statue.png").convert("RGB").resize((460 * K, 460 * K), Image.LANCZOS)
    a = np.asarray(photo.filter(ImageFilter.GaussianBlur(2)), float)
    lum = a @ [.35, .45, .2]
    yy, xx = np.mgrid[0:460 * K, 0:460 * K] / K

    def poly(*pts):
        im = Image.new("L", (460 * K, 460 * K))
        ImageDraw.Draw(im).polygon([(x * K, y * K) for x, y in pts], fill=255)
        return np.asarray(im) > 0

    right = [(253, 75), (270, 80), (283, 88), (300, 98), (315, 112), (325, 127), (333, 145), (340, 165), (347, 190), (354, 215),
             (360, 245), (367, 280), (372, 310), (376, 333), (374, 340), (390, 347), (410, 358), (430, 368), (445, 377), (460, 389)]
    mask = nd.gaussian_filter((lum > 34).astype(float), 3) > .5
    mask &= poly((0, 0), (253, 0), *right, (460, 460), (0, 460))
    lab, _ = nd.label(mask)
    mask = nd.binary_fill_holes(lab == lab[250 * K, 250 * K])

    band = poly((112, 125), (150, 119), (185, 121), (230, 125), (286, 138), (287, 151), (250, 141), (215, 137), (185, 133), (150, 136), (112, 142))
    hair = poly((112, 141), (150, 135), (185, 132), (215, 136), (250, 140), (287, 150), (294, 168), (298, 192), (295, 214), (283, 227), (262, 229),
                (245, 222), (226, 216), (221, 195), (222, 175), (214, 160), (204, 151), (192, 144), (175, 142), (157, 144), (148, 152), (136, 158), (126, 168), (112, 160))
    cap = poly((100, 126), (150, 120), (185, 122), (230, 126), (287, 139), (289, 105), (283, 60), (100, 50))
    back = poly((280, 60), (287, 106), (301, 135), (322, 215), (343, 280), (357, 335), (376, 340), (400, 330), (390, 60))
    front = poly((287, 106), (301, 135), (322, 215), (343, 280), (357, 336), (303, 339), (303, 310), (297, 275), (287, 228), (299, 200), (294, 168), (287, 150))
    chest = poly((303, 337), (376, 336), (374, 341), (345, 355), (318, 375), (295, 405), (270, 435), (252, 462), (206, 462), (225, 405), (250, 375), (275, 350))
    left = poly((186, 300), (192, 304), (203, 350), (206, 372), (180, 410), (153, 462), (100, 462), (150, 395))

    v = np.clip((lum - 45) / 175, 0, 1)
    v = np.clip(v + .35 * (v - nd.gaussian_filter(v, 14)), 0, 1)
    out = ramp(np.clip(v * 1.12 - .02, 0, 1), ["#3b1d14", "#7c3f29", "#b86f48", "#d3966a", "#e6b98c", "#f3dab4"])
    out[hair] = ramp(np.clip(v * 1.5, 0, 1), ["#120b0a", "#2c1913", "#5a3320", "#96613a", "#c48f58"])[hair]
    gold = ramp(np.clip(v * 1.35, 0, 1), ["#4a2a10", "#94601d", "#d39a32", "#efc665", "#f9e6ab"])
    blue = ramp(np.clip(v * 1.35, 0, 1), ["#0c1c30", "#173f66", "#22659a", "#4d93b8", "#9cc6cf"])
    c = xx - (.5 + np.clip(xx - 152, 0, 120) * .003) * (122 - yy)
    for region, phase, period in ((cap, c, 25), (back, yy - 1.05 * (xx - 300), 27), (front, yy + .05 * xx, 21),
                                  (chest, yy - .28 * xx, 21), (left, yy + .55 * xx, 21)):
        stripe = (phase / period) % 1 < .5
        out[region] = np.where(stripe[..., None], gold, blue)[region]
        line = np.minimum((phase / period * 2) % 1, 1 - (phase / period * 2) % 1) * period / 2 < .8
        out[region & line] = rgb("#2a1712")
    out[band] = ramp(np.clip(v * 1.3, 0, 1), ["#3c0f0c", "#7f241b", "#b23f2a", "#d8714c"])[band]

    # painted eye and brow, and the dark contour every ancient mosaic figure has
    im = Image.fromarray(out.astype("uint8"))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * K, y * K) for x, y in pts]
    d.polygon(P([(160, 184), (164, 177), (170, 175), (177, 177), (182, 181), (175, 185), (167, 186)]), fill="#f6ead0")
    d.ellipse(P([(161.5, 175.5), (170.5, 185.5)]), fill="#1c100c")
    d.line(P([(158, 185), (162, 177), (169, 173), (177, 175), (186, 181)]), fill="#1c100c", width=7, joint="curve")
    d.line(P([(160, 185), (168, 187), (177, 185)]), fill="#5b2d1e", width=4)
    d.line(P([(143, 172), (152, 166), (165, 162), (180, 163), (193, 169)]), fill="#3a1c12", width=8, joint="curve")
    d.line(P([(141, 249), (150, 248.500), (168, 249)]), fill="#6b2219", width=7)
    for edge in ([(287, 106), (301, 135), (322, 215), (343, 280), (357, 336)], [(287, 228), (297, 275), (303, 310), (303, 339), (275, 351), (250, 375), (225, 405), (206, 462)],
                 [(374, 341), (345, 355), (318, 375), (295, 405), (270, 435), (252, 462)], [(192, 304), (203, 350), (206, 372), (180, 410), (153, 462)]):
        d.line(P(edge), fill="#241310", width=7, joint="curve")
    out = np.asarray(im, float).copy()
    rim = mask & ~nd.binary_erosion(mask, iterations=6, border_value=1)
    out[rim] = rgb("#1f110e")
    size = round(460 * scale)
    img = Image.fromarray(out.astype("uint8")).resize((size, size), Image.LANCZOS)
    m = Image.fromarray((mask * 255).astype("uint8")).resize((size, size), Image.LANCZOS)
    return np.asarray(img, float), np.asarray(m, float) / 255


# ---------- tesserae ----------
def mosaic(img, size, seed=1, rounds=12, grout="#5f4f3d"):
    """img: H x W x 3 floats. size: tessera width in pixels, a number or an H x W map."""
    rng = np.random.default_rng(seed)
    H, W = img.shape[:2]
    size = np.broadcast_to(np.asarray(size, float), (H, W))
    # rows of stones follow the nearest outlines
    J = np.zeros((3, H, W))
    grad = np.zeros((H, W))
    for ch in range(3):
        g = nd.gaussian_filter(img[..., ch], 1.6)
        gx, gy = nd.sobel(g, 1), nd.sobel(g, 0)
        grad += gx ** 2 + gy ** 2
        J += np.stack([gx * gx, gy * gy, gx * gy])
    far = sum(np.stack([nd.gaussian_filter(j, s) for j in J]) / s ** 1.5 for s in (4, 10, 26, 60))
    theta = .5 * np.arctan2(2 * far[2], far[0] - far[1])
    edge = np.clip(np.sqrt(grad) / 160, 0, 1)

    count = int((1 / size ** 2).sum())
    p = (1 / size ** 2).ravel()
    pick = rng.choice(H * W, count, replace=False, p=p / p.sum())
    pts = np.stack([pick % W, pick // W], 1) + rng.random((count, 2))

    def assign(step, k):
        ys, xs = np.mgrid[0:H:step, 0:W:step]
        q = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
        _, idx = cKDTree(pts).query(q, k=k, workers=2)
        ix, iy = np.clip(pts[:, 0].astype(int), 0, W - 1), np.clip(pts[:, 1].astype(int), 0, H - 1)
        th = theta[iy, ix]
        dx, dy = q[:, None, 0] - pts[idx, 0], q[:, None, 1] - pts[idx, 1]
        c, s = np.cos(th)[idx], np.sin(th)[idx]
        return ys, xs, idx, np.maximum(np.abs(dx * c + dy * s), np.abs(-dx * s + dy * c))

    for _ in range(rounds):
        ys, xs, idx, d = assign(2, 5)
        own = idx[np.arange(len(idx)), d.argmin(1)]
        w = ((1 - .93 * edge) / size ** 4 * 1e4)[ys.ravel(), xs.ravel()]
        tot = np.bincount(own, w, count)
        ok = tot > 0
        for a, q in ((0, xs), (1, ys)):
            pts[ok, a] = np.bincount(own, w * q.ravel(), count)[ok] / tot[ok]

    ys, xs, idx, d = assign(1, 6)
    order = np.argsort(d, 1)[:, :2]
    rows = np.arange(len(d))
    own, gap = idx[rows, order[:, 0]], d[rows, order[:, 1]] - d[rows, order[:, 0]]
    w = (1 - .95 * edge).ravel() ** 2 + 1e-4
    tot = np.bincount(own, w, count) + 1e-9
    col = np.stack([np.bincount(own, w * img[..., i].ravel(), count) / tot for i in range(3)], 1)
    col = col * (1 + rng.normal(0, .055, (count, 1))) + rng.normal(0, 3.2, (count, 3))
    tilt = rng.normal(0, .035, (count, 2))  # every stone catches the light a little differently
    rel = (np.stack([xs.ravel(), ys.ravel()], 1) - pts[own]) / size.ravel()[:, None]
    out = col[own] * (1 + (rel * tilt[own]).sum(1) * 2 - .05 * rel.sum(1))[:, None]
    joint = np.clip((1.9 - gap) / 1.2, 0, 1)[:, None]
    out = out * (1 - joint) + (out * .38 + rgb(grout) * .5) * joint
    return np.clip(out.reshape(H, W, 3), 0, 255)
