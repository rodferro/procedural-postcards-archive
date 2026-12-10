"""Wildflowers: small flower heads in drifts over the ground (Phase 2).

Asset generator in world coordinates. Candidates come from `scatter.area` (a jittered grid over what the camera sees,
thinned by a clumpy density noise), so flowers gather in drifts with bare gaps. Each drift is mostly one colour: a
low-frequency noise picks the colour from a weighted list, with a share of strays. A head is a small camera-facing
diamond sized in target pixels at its depth (so far flowers stay one or two pixels, never sub-pixel), standing a
little above the ground. The material emits the vertex colour and writes the `accent` AOV, so finishing protects the
flowers from palette snapping and gives them their own small palette."""
import numpy as np
from .. import noise

DEFAULTS = {
    "y_range": [6.0, 120.0],     # depth band, metres
    "spacing": 0.25,             # candidate spacing at the near edge (metres), growing with depth...
    "spacing_growth": 1.0,       # ...as (y / y0) ** growth (about constant count per screen area at 1)
    "density_scale": 6.0,        # drift size (metres)
    "threshold": 0.55,           # density noise threshold: higher, smaller and fewer drifts (noise range 0.3..0.7)
    "falloff": [20.0, 120.0],    # beyond this depth band, flowers thin out to none
    "edge_fade": 0.0,            # 0: every candidate in a drift; >0: keep by in-drift vigour ** edge_fade, so drifts are
                                 #    dense at their hearts and fade at their edges
    "colors": [["#f2d64b", 3.0], ["#f4f1e6", 2.0], ["#a77fd6", 1.5], ["#e88bb2", 1.0]],   # [colour, weight]
    "color_scale": 9.0,          # drift colour noise scale (metres)
    "stray": 0.12,               # share of flowers in a random colour
    "size_px": [1.0, 2.2],       # head size in target pixels...
    "ref_width_px": 640,         # ...at this frame width
    "stem": [0.08, 0.3],         # head height above the ground (metres)
    "shade": [0.8, 1.1],         # per-head brightness
}


def resolve(params):
    p = dict(DEFAULTS)
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"wildflowers: unknown parameters {sorted(unknown)}")
    p.update(params)
    return p


def build(params, rng, frame, ground_z, col, component, material, exclude=None):
    """`ground_z(x, y)` gives the ground height (nan where there is none); `exclude(x, y)` marks points to skip
    (the path). Returns (object, stats)."""
    from .. import util
    from ..placement import scatter
    p = resolve(params)
    seed = int(rng.integers(1, 2**31))
    x, y, vig, st = scatter.area(rng, frame, p["y_range"], p["spacing"], p["spacing_growth"], p["density_scale"],
                                 p["threshold"])
    f0, f1 = p["falloff"]
    keep = rng.random(len(x)) < 1 - noise.smoothstep(f0, f1, y)
    if p["edge_fade"]:
        keep &= rng.random(len(x)) < vig ** p["edge_fade"]
    if exclude is not None:
        keep &= ~exclude(x, y)
    x, y, vig = x[keep], y[keep], vig[keep]
    z = ground_z(x, y)
    ok = ~np.isnan(z)
    x, y, z, vig = x[ok], y[ok], z[ok], vig[ok]
    n = len(x)
    # drift colour: low-frequency noise ranked into the weighted colour list, plus strays
    names = [c for c, _ in p["colors"]]
    w = np.array([wt for _, wt in p["colors"]], float); w /= w.sum()
    cn = noise.fbm2(x / p["color_scale"], y / p["color_scale"], seed + 3, 2)
    q = np.argsort(np.argsort(cn)) / max(n - 1, 1)                     # rank 0..1, so the weights hold
    which = np.searchsorted(np.cumsum(w), q, side="right").clip(0, len(w) - 1)
    stray = rng.random(n) < p["stray"]
    which = np.where(stray, rng.choice(len(w), n, p=w), which)
    lin = np.array([util.srgb(c) for c in names])
    shade = rng.uniform(*p["shade"], n)
    colors = lin[which] * shade[:, None]
    # camera-facing diamonds, sized in target pixels at their depth
    mpp = frame.k * y / p["ref_width_px"]
    s = rng.uniform(*p["size_px"], n) * mpp * (0.8 + 0.4 * vig)
    h = z + rng.uniform(*p["stem"], n)
    view = np.stack([x - frame.pos[0], y - frame.pos[1]], 1)
    side = np.stack([view[:, 1], -view[:, 0]], 1) / np.maximum(np.hypot(*view.T), 1e-9)[:, None]
    V = np.zeros((n, 4, 3))
    V[:, 0, :2] = np.stack([x, y], 1) - side * s[:, None] / 2; V[:, 0, 2] = h
    V[:, 1, :2] = np.stack([x, y], 1); V[:, 1, 2] = h - s / 2
    V[:, 2, :2] = np.stack([x, y], 1) + side * s[:, None] / 2; V[:, 2, 2] = h
    V[:, 3, :2] = np.stack([x, y], 1); V[:, 3, 2] = h + s / 2
    F = (np.arange(n)[:, None] * 4 + np.arange(4)[None]).reshape(n, 4)
    me = util.mesh_data("wildflowers", V.reshape(-1, 3), F, np.repeat(colors, 4, 0))
    me.materials.append(material)
    o = util.obj("wildflowers", me, col, component, "grass")
    st.update(flowers=int(n), by_color={c: int((which == i).sum()) for i, c in enumerate(names)})
    return o, st


def material(name="wildflowers"):
    """Flat emitted vertex colour; writes the `accent` AOV (passes builds) so finishing protects the heads."""
    from .. import util
    m, n = util.material(name)
    vc = n.new("ShaderNodeVertexColor", layer_name="col").outputs["Color"]
    em = n.new("ShaderNodeEmission", {"Color": vc, "Strength": 1.0}).outputs[0]
    out = n.new("ShaderNodeOutputMaterial")
    if util.AOVS:
        n.new("ShaderNodeOutputAOV", {"Value": 1.0}, aov_name="accent")
    return m, n, em, out
