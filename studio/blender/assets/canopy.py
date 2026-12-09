"""Canopy stands: an abstract representation for distant conifer forest (milestone 1A.2 study).

An alternative to individual tree assets for vegetation a few pixels tall, not a replacement. One stand is a low,
lumpy body with a row of spires on top. Each spire is folded along its centre line (two faces, turned to the left
and right flank), so a side light gives every spire a lit half and a shaded half: the readable two-tone conifer shape
pixel art uses, with the body as a third, mid tone. Sizes are in target pixels (at the reference 320 px width), so
stands stay readable at every depth instead of shrinking to noise; the scene converts with metres per pixel."""
import numpy as np

DEFAULTS = {
    "width_px": [5.0, 14.0],      # stand width
    "body_px": [1.0, 2.2],        # body height above the ground
    "spire_px": [2.5, 5.0],       # spire height above the body
    "spire_gap_px": 2.2,          # spacing between spire centres
    "spire_aspect": [0.32, 0.45], # half-width / height
    "fold": 0.6,                  # how far the spire's centre line comes toward the viewer (x half-width)
    "body_tilt": 0.35,            # body top leans back by this x its height (its face turns a little upward)
    "segments": 6,                # body columns
    "foliage": "#43774a",
    "tint_jitter": 0.06,
}


def resolve(params):
    p = dict(DEFAULTS)
    p.update(params)
    return p


def stand(p, rng, mpp):
    """One stand in local coordinates (x across, facing -y, z up), in metres for `mpp` metres per pixel."""
    W = rng.uniform(*p["width_px"]) * mpp
    B = rng.uniform(*p["body_px"]) * mpp
    V, F = [], []
    # body: a strip of quads from below the ground to a lumpy top, ends rounded down
    m = p["segments"]
    xs = np.linspace(-W / 2, W / 2, m + 1)
    top = B * (0.75 + 0.5 * rng.random(m + 1)) * (1 - 0.6 * (2 * xs / W) ** 4)
    for x, t in zip(xs, top):
        V += [[x, 0.0, -B], [x, p["body_tilt"] * t, t]]
    for i in range(m):
        a = 2 * i
        F += [[a, a + 2, a + 3], [a, a + 3, a + 1]]
    # spires: evenly spread with jitter, taller toward the middle of the stand
    k = max(1, int(round(W / (p["spire_gap_px"] * mpp))))
    cs = (np.arange(k) + 0.5) / k * W - W / 2 + rng.uniform(-0.3, 0.3, k) * W / k
    for c in cs:
        env = 1 - 0.45 * abs(2 * c / W) ** 2
        h = rng.uniform(*p["spire_px"]) * mpp * env
        w = h * rng.uniform(*p["spire_aspect"])
        z0 = float(np.interp(c, xs, top)) * 0.7
        yb = p["body_tilt"] * z0 * 0.5 + rng.uniform(0, 0.15) * mpp   # small depth jitter: no z-fighting
        base = len(V)
        V += [[c - w, yb, z0], [c + w, yb, z0], [c, yb, z0 + h], [c, yb - p["fold"] * w, z0 + 0.3 * h]]
        F += [[base, base + 3, base + 2], [base + 3, base + 1, base + 2]]
    return np.asarray(V, float), np.asarray(F, int)


def build_stands(params, rng, x, y, z, mpp, foliage_lin):
    """Merged geometry for stands at ground points (x, y, z), each turned to face a camera at the origin."""
    p = resolve(params)
    Vs, Fs, Cs, off = [], [], [], 0
    for xi, yi, zi, mi in zip(x, y, z, mpp):
        v, f = stand(p, rng, mi)
        yaw = np.arctan2(-xi, yi)
        c, s = np.cos(yaw), np.sin(yaw)
        v = np.stack([v[:, 0] * c - v[:, 1] * s + xi, v[:, 0] * s + v[:, 1] * c + yi, v[:, 2] + zi], 1)
        Vs.append(v); Fs.append(f + off); off += len(v)
        Cs.append(np.broadcast_to(np.asarray(foliage_lin) * (1 + rng.normal(0, p["tint_jitter"])), v.shape))
    return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Cs)
