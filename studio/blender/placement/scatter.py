"""Deterministic placement along a band (rows of trees on a shoreline, for example).

Positions sit on a jittered grid along x; a 1D density noise opens gaps and also scales heights (trees are taller
where the stand is dense), which gives the irregular, clumped tree lines of the reference."""
import numpy as np
from .. import noise


def band(rng, x_range, y_range, spacing, density_scale, threshold, jitter=0.6):
    seed = int(rng.integers(1, 2**31))
    xs = np.arange(x_range[0], x_range[1], spacing)
    xs = xs + (rng.uniform(-0.5, 0.5, len(xs)) * jitter) * spacing
    dens = noise.fbm2(xs / density_scale, np.full_like(xs, 0.5), seed, 3)
    keep = dens > threshold
    ys = rng.uniform(*y_range, len(xs))
    vigour = np.clip((dens - threshold) / (1 - threshold) * 2.2, 0, 1)
    return xs[keep], ys[keep], vigour[keep], {"candidates": int(len(xs)), "kept": int(keep.sum())}


def area(rng, frame, y_range, spacing, spacing_growth, density_scale, threshold, clearing_scale=None,
         clearing_threshold=0.0, margin=0.15):
    """Points over the ground the camera sees, between depths y_range: a jittered grid whose spacing grows with
    depth (spacing * (y / y0) ** spacing_growth, so the count per screen area stays similar), thinned by a
    clumpy density noise and cut by larger clearings. Returns x, y, vigour (0..1 within the clumps)."""
    seed = int(rng.integers(1, 2**31))
    y0, y1 = y_range
    xs_all, ys_all = [], []
    y = float(y0)
    while y < y1:
        s = spacing * (y / y0) ** spacing_growth
        half = (0.5 + margin) * frame.k * y
        xs = np.arange(frame.pos[0] - half, frame.pos[0] + half, s)
        xs = xs + rng.uniform(-0.45, 0.45, len(xs)) * s
        ys = y + rng.uniform(-0.45, 0.45, len(xs)) * s
        xs_all.append(xs); ys_all.append(ys)
        y += s
    x = np.concatenate(xs_all); y = np.concatenate(ys_all)
    dens = noise.fbm2(x / density_scale, y / density_scale, seed, 4)
    keep = dens > threshold
    if clearing_scale:
        clear = noise.fbm2(x / clearing_scale + 5.3, y / clearing_scale, seed + 9, 3)
        keep &= clear > clearing_threshold
    vigour = np.clip((dens - threshold) / (1 - threshold) * 2.5, 0, 1)
    return x[keep], y[keep], vigour[keep], {"candidates": int(len(x)), "kept": int(keep.sum())}
