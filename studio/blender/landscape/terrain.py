"""Heightfield terrain: ridged or fbm noise over a rectangle, shaped by a depth envelope and optional landmarks.

Landscape generator (not a placeable asset): it is built in world coordinates over an extent the scene chooses.
Landmarks are explicit composition controls (a peak where the picture needs one), blended with the same noise so
they read as part of the range. `heights()` is pure NumPy; `build()` makes the mesh."""
import numpy as np
from .. import noise

DEFAULTS = {
    "extent": [-15000, 15000, 9000, 20000],  # x0, x1, y0, y1 in metres
    "cell": 50.0,
    "kind": "ridged",                        # ridged | fbm
    "scale": 4000.0,                         # feature size, metres
    "octaves": 6,
    "amplitude": 1400.0,
    "base": 0.0,
    "rise": [0, 0],                          # heights ramp in over this y range (0..1), e.g. from a shoreline
    "fall": None,                            # and out over this one (the far edge)
    "landmarks": [],                         # {x, y, height, radius, power, arms, arm_depth, arm_phase_deg, skew}
    "warp": 0.0,                             # domain warp, metres: bends ridges into irregular, non-grid shapes
    "lean": None,                            # [direction_deg, amount]: ridges lean one way (steep and gentle sides)
    "shore": None,                           # [y_start, width, lift]: ground climbing out of the water
    "shade": None,                           # {"light": [az, el], "smooth_m", "shadow_m", "shadow_k"}: bake a
                                             # stylised light value (vertex attribute "light", 0..1)
}


def resolve(params):
    p = dict(DEFAULTS)
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"terrain: unknown parameters {sorted(unknown)}")
    p.update(params)
    return p


def heights(p, seed, X, Y):
    if p["warp"]:
        w = p["warp"] / p["scale"]
        wx = noise.fbm2(X / p["scale"] * 0.7 + 11.3, Y / p["scale"] * 0.7, seed + 501, 3) - 0.5
        wy = noise.fbm2(X / p["scale"] * 0.7, Y / p["scale"] * 0.7 + 7.1, seed + 502, 3) - 0.5
        X, Y = X + 2 * w * wx * p["scale"], Y + 2 * w * wy * p["scale"]
    sx, sy = X / p["scale"], Y / p["scale"]
    field = noise.ridged2 if p["kind"] == "ridged" else noise.fbm2
    n = field(sx, sy, seed, p["octaves"])
    if p["lean"]:
        # sample again a little downhill-shifted in proportion to height: crests move one way, so one flank is steep
        a, amount = np.radians(p["lean"][0]), p["lean"][1]
        n = field(sx + np.sin(a) * amount * n, sy + np.cos(a) * amount * n, seed, p["octaves"])
    env = np.ones_like(X)
    r0, r1 = p["rise"]
    if r1 > r0:
        env = noise.smoothstep(r0, r1, Y)
    if p["fall"]:
        env = env * (1 - noise.smoothstep(p["fall"][0], p["fall"][1], Y))
    h = p["base"] + p["amplitude"] * n * env
    for lm in p["landmarks"]:
        R = lm["radius"]
        dx, dy = X - lm["x"], Y - lm["y"]
        d = np.hypot(dx, dy) / R
        if lm.get("skew"):
            # the summit sits off-centre: one face long and gentle, the other short and steep
            k = np.clip(1 - d, 0, 1)
            dx, dy = dx - lm["skew"][0] * R * k, dy - lm["skew"][1] * R * k
            d = np.hypot(dx, dy) / R
        if lm.get("arms"):
            # radiating ridges (aretes): the footprint is star-shaped, so contours pinch between the arms
            th = np.arctan2(dy, dx) + np.radians(lm.get("arm_phase_deg", 0))
            star = 1 - lm.get("arm_depth", 0.35) * (1 - np.abs(np.cos(lm["arms"] * th / 2)) ** 0.6)
            star = star * (0.85 + 0.3 * noise.value1(th * 3 + lm["x"] * 1e-3, seed + 77))
            d = d / star
        cone = np.clip(1 - d, 0, 1) ** lm.get("power", 1.4)
        # the landmark keeps the range's texture: its ridges ride on the cone
        peak = lm["height"] * cone * (0.82 + 0.3 * n)
        h = np.maximum(h, peak)
    if p["shore"]:
        y_start, width, lift = p["shore"]
        h = h + lift * noise.smoothstep(y_start, y_start + width, Y)
    return h


def build(params, rng, name, col, component, role, material):
    from .. import util
    p = resolve(params)
    x0, x1, y0, y1 = p["extent"]
    xs = np.arange(x0, x1 + p["cell"] / 2, p["cell"])
    ys = np.arange(y0, y1 + p["cell"] / 2, p["cell"])
    X, Y = np.meshgrid(xs, ys)
    seed = int(rng.integers(1, 2**31))
    Z = heights(p, seed, X, Y)
    nx = len(xs)
    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    i = (np.arange(len(ys) - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    faces = np.stack([i, i + 1, i + nx + 1, i + nx], 1)
    me = util.mesh_data(name, verts, faces)
    if p["shade"]:
        a = me.attributes.new("light", "FLOAT", "POINT")
        a.data.foreach_set("value", bake_light(Z, p["cell"], p["shade"]).ravel().astype(np.float32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.materials.append(material)
    o = util.obj(name, me, col, component, role)
    sample = lambda x, y: heights(p, seed, np.asarray(x, float), np.asarray(y, float))
    return o, sample, {"vertices": len(verts), "height_max": float(Z.max()), "height_min": float(Z.min())}


def _blur(Z, sigma):
    """Separable Gaussian blur (edge-padded), sigma in cells."""
    if sigma < 0.5:
        return Z
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    P = np.pad(Z, r, mode="edge")
    P = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 1, P)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 0, P)


def bake_light(Z, cell, shade):
    """Stylised light per vertex: dot(normal of the smoothed surface, art light) * .5 + .5, darkened where the smoothed
    surface toward the light rises above a ray at the light's elevation (cast shadow). Smoothing sets the scale of the
    shapes the shading draws: big faces, not every noise facet."""
    from .. import util
    lx, ly, lz = util.sun_vector(*shade["light"])
    Zb = _blur(Z, shade.get("smooth_m", 200.0) / cell)
    gy, gx = np.gradient(Zb, cell)
    nrm = np.stack([-gx, -gy, np.ones_like(Zb)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    v = (nrm @ np.array([lx, ly, lz])) * 0.5 + 0.5
    if shade.get("shadow_m"):
        hl = np.hypot(lx, ly)
        dx, dy, tan = lx / hl, ly / hl, lz / hl
        ny, nx = Zb.shape
        I, J = np.mgrid[0:ny, 0:nx]
        shadow = np.zeros_like(Zb, bool)
        for s in range(1, int(shade["shadow_m"] / cell) + 1):
            ii = np.clip(np.rint(I + dy * s).astype(int), 0, ny - 1)
            jj = np.clip(np.rint(J + dx * s).astype(int), 0, nx - 1)
            shadow |= Zb[ii, jj] > Zb + tan * s * cell
        v = np.where(shadow, v * shade.get("shadow_k", 0.6), v)
    return v
