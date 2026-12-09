"""Near bank: a strip of ground with an irregular water edge, and grass blades along it.

Landscape generator in world coordinates. The edge wanders with 1D noise; blades are thin triangles, densest near the
edge, with varied height and lean, so their tops make the broken fringe the reference draws one pixel column at a
time."""
import math
import numpy as np
from .. import noise

DEFAULTS = {
    "x_range": [-60, 60],
    "y_back": 12.0,          # bank from here...
    "edge_y": 30.0,          # ...to its water edge (metres from the camera)
    "edge_wander": 1.6,
    "top_z": 1.0,
    "cell": 0.25,
    "grass_band": 3.5,       # metres of grass behind the edge
    "grass_density": 22.0,   # blades per square metre at the edge
    "grass_height": [0.12, 0.55],
    "grass_width": 0.07,
    "tufts": None,           # {"per_m", "blades", "spread", "height", "band", "fill"}: clumped grass instead of even
}


def resolve(params):
    p = dict(DEFAULTS); p.update(params)
    return p


def edge(p, seed, x):
    return p["edge_y"] + p["edge_wander"] * (noise.value1(x / 9.0, seed) - 0.5) * 2 \
        + 0.35 * (noise.value1(x / 1.7, seed + 5) - 0.5)


def build(params, rng, col, component, ground_mat, grass_mat):
    from .. import util
    p = resolve(params)
    seed = int(rng.integers(1, 2**31))
    xs = np.arange(p["x_range"][0], p["x_range"][1] + 1e-6, p["cell"])
    ys = np.arange(p["y_back"], p["edge_y"] + p["edge_wander"] + 2.0, p["cell"])
    X, Y = np.meshgrid(xs, ys)
    E = edge(p, seed, X)
    bump = 0.12 * (noise.fbm2(X / 3.0, Y / 3.0, seed + 11, 3) - 0.5)
    Z = p["top_z"] + bump - (p["top_z"] + 0.8) * noise.smoothstep(E - 0.6, E + 0.5, Y)
    nx = len(xs)
    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    i = (np.arange(len(ys) - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    me = util.mesh_data("bank", verts, np.stack([i, i + 1, i + nx + 1, i + nx], 1))
    me.materials.append(ground_mat)
    ground = util.obj("bank", me, col, component, "bank")

    if p["tufts"]:
        v, c, n = _tufts(p, rng, seed)
        return _finish(p, util, ground, v, c, n, col, component, grass_mat)
    # grass blades: Poisson-ish counts per cell, denser toward the edge
    area = (p["x_range"][1] - p["x_range"][0]) * p["grass_band"]
    n = int(area * p["grass_density"] * 0.6)
    bx = rng.uniform(*p["x_range"], n)
    depth = rng.power(1.8, n) * p["grass_band"]       # metres back from the edge, skewed toward it
    by = edge(p, seed, bx) - 0.35 - depth
    by_z = p["top_z"] + 0.12 * (noise.fbm2(bx / 3.0, by / 3.0, seed + 11, 3) - 0.5)
    tuft = noise.value1(bx / 0.9, seed + 3)            # clumps: tall tufts and bare patches
    hgt = rng.uniform(*p["grass_height"], n) * (0.35 + 0.9 * tuft)
    lean = rng.normal(0, 0.18, n) + 0.08
    w = p["grass_width"] * rng.uniform(0.6, 1.3, n)
    v = np.zeros((n * 3, 3))
    v[0::3] = np.stack([bx - w / 2, by, by_z - 0.05], 1)
    v[1::3] = np.stack([bx + w / 2, by, by_z - 0.05], 1)
    v[2::3] = np.stack([bx + lean * hgt, by + rng.normal(0, 0.05, n), by_z + hgt], 1)
    shade = rng.uniform(0.7, 1.15, n)
    c = np.repeat(shade[:, None] * [1, 1, 1], 3, 0)
    c[0::3] *= 0.55; c[1::3] *= 0.55                  # darker at the root
    faces = np.arange(n * 3).reshape(n, 3)
    gm = util.mesh_data("grass", v, faces, colors=c)
    gm.materials.append(grass_mat)
    grass = util.obj("grass", gm, col, component, "grass")
    return ground, grass, {"blades": n}


def _tufts(p, rng, seed):
    """Clumps: each tuft is a fan of blades leaning out from its centre, so it reads as one shape at a few pixels;
    between tufts, a sparse low fill."""
    t = p["tufts"]
    width = p["x_range"][1] - p["x_range"][0]
    nt = int(width * t["per_m"])
    cx = rng.uniform(*p["x_range"], nt)
    cy = edge(p, seed, cx) - 0.3 - rng.power(1.5, nt) * t["band"]
    th = rng.uniform(*t["height"], nt) * (0.6 + 0.6 * noise.value1(cx / 2.5, seed + 3))
    counts = rng.integers(t["blades"][0], t["blades"][1] + 1, nt)
    bx = np.repeat(cx, counts) + rng.normal(0, t["spread"], counts.sum())
    by = np.repeat(cy, counts) + rng.normal(0, t["spread"] * 0.6, counts.sum())
    off = (bx - np.repeat(cx, counts)) / t["spread"]
    hgt = np.repeat(th, counts) * rng.uniform(0.45, 1.0, counts.sum()) * (1 - 0.25 * np.abs(off).clip(0, 2))
    lean = off * 0.22 + rng.normal(0, 0.08, len(bx))
    nf = int(width * t["fill"])                             # low sparse fill between tufts
    fx = rng.uniform(*p["x_range"], nf)
    fy = edge(p, seed, fx) - 0.3 - rng.uniform(0, t["band"], nf)
    bx, by = np.concatenate([bx, fx]), np.concatenate([by, fy])
    hgt = np.concatenate([hgt, rng.uniform(0.05, 0.18, nf)])
    lean = np.concatenate([lean, rng.normal(0, 0.15, nf)])
    shade = np.concatenate([np.repeat(rng.uniform(0.75, 1.2, nt), counts), rng.uniform(0.6, 0.9, nf)])
    return _blades(p, rng, seed, bx, by, hgt, lean, shade)


def _blades(p, rng, seed, bx, by, hgt, lean, shade):
    n = len(bx)
    bz = p["top_z"] + 0.12 * (noise.fbm2(bx / 3.0, by / 3.0, seed + 11, 3) - 0.5)
    w = p["grass_width"] * rng.uniform(0.6, 1.3, n)
    v = np.zeros((n * 3, 3))
    v[0::3] = np.stack([bx - w / 2, by, bz - 0.05], 1)
    v[1::3] = np.stack([bx + w / 2, by, bz - 0.05], 1)
    v[2::3] = np.stack([bx + lean * hgt, by + rng.normal(0, 0.05, n), bz + hgt], 1)
    c = np.repeat(shade[:, None] * [1, 1, 1], 3, 0)
    c[0::3] *= 0.5; c[1::3] *= 0.5
    return v, c, n


def _finish(p, util, ground, v, c, n, col, component, grass_mat):
    gm = util.mesh_data("grass", v, np.arange(n * 3).reshape(n, 3), colors=c)
    gm.materials.append(grass_mat)
    grass = util.obj("grass", gm, col, component, "grass")
    return ground, grass, {"blades": n}
