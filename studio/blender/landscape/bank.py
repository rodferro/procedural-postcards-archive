"""Near bank: a strip of ground with an irregular water edge, and grass blades along it.

Landscape generator in world coordinates. The edge wanders with 1D noise; blades are thin triangles, densest near the
edge, with varied height and lean, so their tops make the broken fringe the reference draws one pixel column at a
time."""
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
    "clumps": None,          # 1D: {"per_m", "blades", "spread", "height", "depth": [near, far] metres behind the edge}
    "stones": None,          # 1D: {"per_m", "size": [min, max], "depth": [near, far], "squash", "jitter"}
}


def resolve(params):
    p = dict(DEFAULTS); p.update(params)
    return p


def edge(p, seed, x):
    return p["edge_y"] + p["edge_wander"] * (noise.value1(x / 9.0, seed) - 0.5) * 2 \
        + 0.35 * (noise.value1(x / 1.7, seed + 5) - 0.5)


def build(params, rng, col, component, ground_mat, grass_mat, stone_mat=None):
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
        if p["clumps"]:   # drawn after the tufts, so recipes without clumps keep their random stream
            v2, c2, n2 = _clumps(p, rng, seed)
            v, c, n = np.concatenate([v, v2]), np.concatenate([c, c2]), n + n2
        out = _finish(p, util, ground, v, c, n, col, component, grass_mat)
        if p["stones"]:
            out[2]["stones"] = _stones(p, rng, seed, util, col, component, stone_mat)
        return out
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


def _clumps(p, rng, seed):
    """Grass clumps scattered over the whole bank (not only along the edge): small fans of blades on bare ground."""
    c = p["clumps"]
    width = p["x_range"][1] - p["x_range"][0]
    nt = int(width * c["per_m"])
    cx = rng.uniform(*p["x_range"], nt)
    cy = edge(p, seed, cx) - rng.uniform(*c["depth"], nt)
    th = rng.uniform(*c["height"], nt)
    counts = rng.integers(c["blades"][0], c["blades"][1] + 1, nt)
    bx = np.repeat(cx, counts) + rng.normal(0, c["spread"], counts.sum())
    by = np.repeat(cy, counts) + rng.normal(0, c["spread"] * 0.5, counts.sum())
    off = (bx - np.repeat(cx, counts)) / c["spread"]
    hgt = np.repeat(th, counts) * rng.uniform(0.5, 1.0, counts.sum()) * (1 - 0.3 * np.abs(off).clip(0, 2))
    lean = off * 0.25 + rng.normal(0, 0.06, len(bx))
    shade = np.repeat(rng.uniform(0.8, 1.25, nt), counts)
    return _blades(p, rng, seed, bx, by, hgt, lean, shade)


def _stones(p, rng, seed, util, col, component, material):
    """Stones: low, faceted rocks (a jittered, squashed 8x4 sphere, its bottom sunk into the ground), more of them
    near the water edge, some standing in the shallows. Flat facets give two or three tones under the art light."""
    st = p["stones"]
    width = p["x_range"][1] - p["x_range"][0]
    ns = int(width * st["per_m"])
    seg, ring = 8, 4
    V, F, C = [], [], []
    for i in range(ns):
        x = float(rng.uniform(*p["x_range"]))
        y = float(edge(p, seed, np.array([x]))[0] - rng.power(2.0) * (st["depth"][1] - st["depth"][0]) - st["depth"][0])
        r = float(rng.uniform(*st["size"])) / 2
        z0 = p["top_z"] + 0.12 * (float(noise.fbm2(np.array([x / 3.0]), np.array([y / 3.0]), seed + 11, 3)[0]) - 0.5)
        z0 = min(z0, p["top_z"]) if y < edge(p, seed, np.array([x]))[0] - 0.6 else -0.05   # shallows: at the waterline
        th = np.linspace(0, 2 * np.pi, seg, endpoint=False) + rng.uniform(0, 1)
        ph = np.linspace(0.1, 0.8, ring) * np.pi / 2                   # rings from the base up toward the top
        rr = 1 + rng.uniform(-st["jitter"], st["jitter"], (ring, seg))
        vx = r * np.cos(ph)[:, None] * np.cos(th)[None] * rr
        vy = r * np.cos(ph)[:, None] * np.sin(th)[None] * rr * 0.8
        vz = r * st["squash"] * np.sin(ph)[:, None] * np.ones(seg)[None] * rr
        top = np.array([[0.0, 0.0, r * st["squash"]]])
        v = np.concatenate([np.stack([vx, vy, vz], -1).reshape(-1, 3), top]) + [x, y, z0 - 0.25 * r * st["squash"]]
        base = len(np.concatenate(V)) if V else 0
        f = []
        for a in range(ring - 1):
            for b in range(seg):
                i0, i1 = a * seg + b, a * seg + (b + 1) % seg
                f += [[i0, i1, i1 + seg], [i0, i1 + seg, i0 + seg]]
        for b in range(seg):
            f.append([(ring - 1) * seg + b, (ring - 1) * seg + (b + 1) % seg, ring * seg])
        V.append(v); F.append(np.array(f) + base)
        C.append(np.full((len(v), 3), float(rng.uniform(0.85, 1.15))))
    me = util.mesh_data("stones", np.concatenate(V), np.concatenate(F), np.concatenate(C))
    me.materials.append(material)
    util.obj("stones", me, col, component, "rock")
    return ns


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
