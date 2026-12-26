"""Lays a picture in tesserae."""
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)



# ---------- tesserae ----------
def mosaic(img, size, seed=1, rounds=12, grout="#5f4f3d"):
    """img: H x W x 4 floats; stones on empty ground are left out. size: tessera width in pixels, a number or an H x W map."""
    rng = np.random.default_rng(seed)
    H, W = img.shape[:2]
    alpha = img[..., 3] / 255
    solid = img[..., :3] * alpha[..., None] + 128 * (1 - alpha[..., None])
    img = np.where(alpha[..., None] > .02, img[..., :3], 0)
    size = np.broadcast_to(np.asarray(size, float), (H, W))
    # rows of stones follow the nearest outlines
    J = np.zeros((3, H, W))
    grad = np.zeros((H, W))
    for ch in range(3):
        g = nd.gaussian_filter(solid[..., ch], 1.6)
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
    area = np.bincount(own, minlength=count) + 1e-9
    kept = np.bincount(own, alpha.ravel(), count) / area > .5
    w = w * alpha.ravel()
    tot = np.bincount(own, w, count) + 1e-9
    col = np.stack([np.bincount(own, w * img[..., i].ravel(), count) / tot for i in range(3)], 1)
    col = col * (1 + rng.normal(0, .055, (count, 1))) + rng.normal(0, 3.2, (count, 3))
    tilt = rng.normal(0, .035, (count, 2))  # every stone catches the light a little differently
    rel = (np.stack([xs.ravel(), ys.ravel()], 1) - pts[own]) / size.ravel()[:, None]
    out = col[own] * (1 + (rel * tilt[own]).sum(1) * 2 - .05 * rel.sum(1))[:, None]
    joint = np.clip((1.9 - gap) / 1.2, 0, 1)[:, None]
    out = out * (1 - joint) + (out * .38 + rgb(grout) * .5) * joint
    return np.dstack([np.clip(out.reshape(H, W, 3), 0, 255), kept[own].reshape(H, W) * 255.0])
