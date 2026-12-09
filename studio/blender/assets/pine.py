"""Parametric conifer (spruce/fir silhouette), generated from branch clusters rather than stacked cones.

The crown is a set of whorls at irregular heights. Each whorl puts a few drooping branch clusters (fan-shaped pads
with a toothed rim) at irregular azimuths around the trunk; clusters are skipped at random (foliage gaps), vary in
length (and with an optional one-sided bias: wind or light), and are shaded darker toward the trunk. The result is a
silhouette with notches, uneven tiers and asymmetric outline, at any size from a few pixels to a framing tree.

`generate(params, rng)` is pure NumPy and returns geometry in local metres (origin at the trunk base, +Z up); it knows
nothing about scenes, cameras or framing. `material(params)` builds the shared vertex-colour material.
"""
import math
import numpy as np

DEFAULTS = {
    "height": 14.0,          # metres
    "width": 0.30,           # widest crown radius / height
    "crown_base": 0.10,      # bare trunk below this fraction of the height
    "taper": 1.0,            # crown outline exponent: <1 fuller top, >1 more pointed
    "whorls": 14,            # branch tiers
    "whorl_jitter": 0.45,    # 0 = even tier spacing, 1 = very irregular
    "clusters": [4, 7],      # branch clusters per whorl (inclusive range)
    "cluster_arc_deg": [45, 85],
    "gap": 0.14,             # probability a cluster is missing (foliage gaps)
    "length_jitter": 0.22,   # cluster length variation
    "droop": 0.26,           # rim drop / cluster length
    "thickness": 0.22,       # pad thickness at the rim / cluster length
    "core": 0.45,            # inner foliage mass radius / crown reach (0: none, see-through)
    "tooth": 0.4,           # depth of the notches between rim tips
    "asymmetry": 0.12,       # one-sided crown bias (wind, light)
    "lean": 0.02,            # trunk lean at the top / height
    "top_spike": 0.07,       # bare leader at the top / height
    "trunk_radius": 0.016,   # / height
    "detail": 1,             # 0: few faces (distant trees), 1: framing trees
    "foliage": "#2f4a38",    # display sRGB albedo
    "translucency": 0.18,    # backlit needles glow a little at thin edges
    "foliage_jitter": 0.14,  # per-cluster brightness variation
    "inner_shade": 0.45,     # brightness at the trunk end of a cluster (self-shadowing)
    "trunk": "#3a2a20",
    "skirt": 0.0,            # 0..1: how much the lowest tiers are pulled in (a slimmer, less bulky base)
    "skirt_height": 0.3,     # over this fraction of the crown above its base
}


def _lin(hex_color):
    h = hex_color.lstrip("#")
    rgb = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def resolve(params):
    p = dict(DEFAULTS)
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"pine: unknown parameters {sorted(unknown)}")
    p.update(params)
    return p


def generate(params, rng):
    p = resolve(params)
    H = float(p["height"])
    detail = int(p["detail"])
    verts, tris, cols = [], [], []
    foliage, trunk_c = _lin(p["foliage"]), _lin(p["trunk"])
    lean_dir = rng.uniform(0, 2 * math.pi)
    asym_dir = rng.uniform(0, 2 * math.pi)

    def axis(t):  # trunk centre at height fraction t (leaning trees curve gently)
        off = p["lean"] * H * t * t
        return np.array([off * math.cos(lean_dir), off * math.sin(lean_dir), t * H])

    def add(vs, fs, cs):
        base = sum(len(v) for v in verts)
        verts.append(np.asarray(vs, float)); tris.append(np.asarray(fs, int) + base); cols.append(np.asarray(cs, float))

    # trunk: a tapered prism up to the leader
    sides = 5 if detail else 3
    r0 = p["trunk_radius"] * H
    top_t = 1.0
    ring = []
    for t, r in ((-0.03, r0), (top_t, r0 * 0.15)):
        c = axis(max(t, 0)); c[2] = t * H
        ring.append([c + [r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), 0] for k in range(sides)])
    vs = ring[0] + ring[1]
    fs = []
    for k in range(sides):
        a, b = k, (k + 1) % sides
        fs += [[a, b, sides + b], [a, sides + b, sides + a]]
    add(vs, fs, [trunk_c] * len(vs))

    # whorl heights: an even ladder from crown base to below the leader, jittered, a little denser near the top
    n = int(p["whorls"])
    t0, t1 = p["crown_base"], 1 - p["top_spike"]
    u = (np.arange(n) + 0.5 + rng.uniform(-0.5, 0.5, n) * p["whorl_jitter"]) / n
    ts = np.sort(t0 + (t1 - t0) * np.clip(u, 0, 1) ** 0.85)

    # inner mass: an irregular stacked shell around the trunk, so the crown never reads as a skeleton
    if p["core"] > 0:
        sides_c = 7 if detail else 5
        levels = [t0] + list(ts) + [1.0]
        rings = []
        for t in levels:
            env = ((1 - t) / (1 - t0)) ** p["taper"] * _skirt(p, t)
            rr = p["core"] * p["width"] * H * env * rng.uniform(0.8, 1.15, sides_c)
            phi = rng.uniform(0, 2 * math.pi) + np.arange(sides_c) * 2 * math.pi / sides_c
            c = axis(t)
            rings.append(np.stack([c[0] + rr * np.cos(phi), c[1] + rr * np.sin(phi), np.full(sides_c, c[2])], 1))
        vs = np.concatenate(rings)
        fs = []
        for l in range(len(rings) - 1):
            for k in range(sides_c):
                a, b = l * sides_c + k, l * sides_c + (k + 1) % sides_c
                fs += [[a, b, b + sides_c], [a, b + sides_c, a + sides_c]]
        add(vs, fs, [foliage * p["inner_shade"] * 0.8] * len(vs))

    lo, hi = p["clusters"]
    for i, t in enumerate(ts):
        envelope = ((1 - t) / (1 - t0)) ** p["taper"] * _skirt(p, t)
        reach = p["width"] * H * envelope * (0.88 if i == 0 else 1.0)  # lowest whorl a little shorter
        reach = max(reach, 0.035 * H * (1 - t))
        count = int(rng.integers(lo, hi + 1))
        if t > 0.8:  # small top whorls: fewer clusters, the leader shows through
            count = max(2, count - 1)
        phase = rng.uniform(0, 2 * math.pi)
        for k in range(count):
            az = phase + 2 * math.pi * k / count + rng.normal(0, 0.22 * 2 * math.pi / count)
            gap = p["gap"] * (0.4 if t > 0.75 else 1.0)  # the top stays mostly closed
            if rng.random() < gap:
                continue
            L = reach * (1 + rng.uniform(-1, 1) * p["length_jitter"]) * (1 + p["asymmetry"] * math.cos(az - asym_dir))
            arc = math.radians(rng.uniform(*p["cluster_arc_deg"]))
            arc = min(arc, 2 * math.pi / count * 1.35)
            _cluster(add, axis(t), L, az, arc, p, rng, foliage, detail, H)

    # leader: a thin spike with a tiny last tuft
    c = axis(t1)
    tip = axis(1.0)
    w = max(0.012 * H, r0 * 1.2)
    vs = [c + [w, 0, 0], c + [-w * 0.5, w * 0.87, 0], c + [-w * 0.5, -w * 0.87, 0], tip]
    add(vs, [[0, 1, 3], [1, 2, 3], [2, 0, 3]], [foliage * 0.8] * 4)

    v = np.concatenate(verts)
    f = np.concatenate(tris)
    col = np.concatenate(cols)
    return {"verts": v, "faces": f, "colors": col, "params": p}


def _skirt(p, t):
    if not p["skirt"]:
        return 1.0
    u = min(max((t - p["crown_base"]) / p["skirt_height"], 0.0), 1.0)
    return 1 - p["skirt"] * (1 - u * u * (3 - 2 * u))


def silhouette(params, rng):
    """The same tree as a simplified silhouette for trees a few pixels tall: two crossed vertical cards whose
    outlines follow the generator's tiers (irregular whorl heights, uneven left/right reach, notches between tiers).
    Cards stand at +-45 degrees to local +Y, so seen from that side one face turns toward each flank: a low side light
    lights one half and leaves the other in shade. About 40 triangles instead of hundreds."""
    p = resolve(params)
    H = float(p["height"])
    foliage, trunk_c = _lin(p["foliage"]), _lin(p["trunk"])
    n = max(3, int(p["whorls"]))
    t0, t1 = p["crown_base"], 1 - p["top_spike"]
    u = (np.arange(n) + 0.5 + rng.uniform(-0.5, 0.5, n) * p["whorl_jitter"]) / n
    ts = np.sort(t0 + (t1 - t0) * np.clip(u, 0, 1) ** 0.85)[::-1]      # top tier first
    verts, tris, cols = [], [], []
    for card in range(2):
        yaw = math.radians(45 if card == 0 else -45)
        ax, ay = math.cos(yaw), math.sin(yaw)                          # card's horizontal axis
        pts = []                                                       # (offset along axis, z), right side up
        for side in (1, -1):
            outline = [(0.0, H)]
            for t in ts:
                env = ((1 - t) / (1 - t0)) ** p["taper"] * _skirt(p, t)
                reach = p["width"] * H * env * (1 + rng.uniform(-1, 1) * p["length_jitter"])
                tip_z = t * H - p["droop"] * reach * 0.6
                notch = reach * (1 - p["tooth"] * rng.uniform(0.6, 1.0))
                outline += [(notch * 0.55, t * H + 0.04 * H), (reach, tip_z)]
            outline.append((p["trunk_radius"] * H * 1.5, t0 * H * 0.6))
            pts.append([(side * w, z) for w, z in outline])
        base = sum(len(v) for v in verts)
        right, left = pts
        k = len(right)
        vs, cs, fs = [], [], []
        for w, z in right + left:
            vs.append([w * ax, w * ay, z])
            outer = abs(w) / (p["width"] * H + 1e-6)
            cs.append(foliage * (p["inner_shade"] + (1 - p["inner_shade"]) * min(1.0, outer * 1.6)))
        # spine vertices at each outline height for a fan that stays inside a concave outline
        spine0 = len(vs)
        for w, z in right:
            vs.append([0, 0, z]); cs.append(foliage * p["inner_shade"])
        for j in range(k - 1):
            for o in (0, k):                                           # right, then left side
                a, b = o + j, o + j + 1
                fs += [[spine0 + j, a, b], [spine0 + j, b, spine0 + j + 1]]
        verts.append(np.asarray(vs, float)); tris.append(np.asarray(fs, int) + base); cols.append(np.asarray(cs, float))
    # trunk stub
    r = p["trunk_radius"] * H
    base = sum(len(v) for v in verts)
    vs = [[-r, 0, -0.03 * H], [r, 0, -0.03 * H], [r * 0.6, 0, t0 * H + 0.05 * H], [-r * 0.6, 0, t0 * H + 0.05 * H]]
    verts.append(np.asarray(vs)); tris.append(np.array([[0, 1, 2], [0, 2, 3]]) + base); cols.append(np.array([trunk_c] * 4))
    return {"verts": np.concatenate(verts), "faces": np.concatenate(tris), "colors": np.concatenate(cols), "params": p}


def _cluster(add, root, L, az, arc, p, rng, foliage, detail, H):
    """One branch cluster: a drooping, toothed fan pad with thickness, attached at the trunk."""
    segs = 3 if detail else 1                      # tips across the fan
    m = 2 * segs + 1                               # rim points: tips and notches alternate
    angles = az + np.linspace(-arc / 2, arc / 2, m)
    rel = np.linspace(-1, 1, m)
    radius = np.empty(m)
    radius[0::2] = L * rng.uniform(0.88, 1.06, segs + 1)
    radius[1::2] = L * (1 - p["tooth"] * rng.uniform(0.55, 1.0, segs))
    radius[[0, -1]] *= 0.72                        # rounded fan corners
    droop = p["droop"] * L * (1 + 0.35 * rel ** 2) + rng.normal(0, 0.06 * L, m)
    rim = np.stack([root[0] + radius * np.cos(angles), root[1] + radius * np.sin(angles), root[2] - droop], 1)
    bright = max(0.35, 1 + rng.normal(0, p["foliage_jitter"]))
    th = p["thickness"] * L * (1 + 0.25 * rel ** 2)
    rim_lo = rim - np.stack([np.zeros(m), np.zeros(m), th], 1) + np.stack([-0.1 * radius * np.cos(angles), -0.1 * radius * np.sin(angles), np.zeros(m)], 1)
    top = root + [0, 0, 0.08 * L]
    bottom = root - [0, 0, 0.3 * L]
    fol = foliage * bright
    inner = p["inner_shade"]
    vs = [top, bottom] + list(rim) + list(rim_lo)
    cs = [fol * inner, fol * inner * 0.6] + [fol] * m + [fol * (0.5 + 0.5 * inner)] * m
    R, Q = 2, 2 + m                                # rim (upper edge), rim (lower edge)
    fs = []
    if detail:
        # a mid ring arches the pad (convex upper surface) so light falls off across the cluster
        mid_r = 0.5 * radius
        mid = np.stack([root[0] + mid_r * np.cos(angles), root[1] + mid_r * np.sin(angles),
                        root[2] - 0.2 * droop + 0.07 * L], 1)
        M = len(vs)
        vs += list(mid)
        cs += [fol * (inner + 1) / 2] * m
        for j in range(m - 1):
            fs += [[0, M + j, M + j + 1], [M + j, R + j, R + j + 1], [M + j, R + j + 1, M + j + 1]]
    else:
        for j in range(m - 1):
            fs += [[0, R + j, R + j + 1]]
    for j in range(m - 1):
        fs += [[R + j, Q + j, Q + j + 1], [R + j, Q + j + 1, R + j + 1],   # outer face of the pad
               [1, Q + j + 1, Q + j]]                                      # underside
    fs += [[0, Q, R], [0, 1, Q], [0, R + m - 1, Q + m - 1], [0, Q + m - 1, 1]]  # close the two sides
    add(vs, fs, cs)


def material(name="pine", translucency=DEFAULTS["translucency"], rim=None):
    """Vertex-colour foliage and bark, matte, with a little translucency for back light.

    `rim` ({"color", "strength", "power", "sun_vector"}) adds a stylised rim: emission on surfaces seen at a grazing
    angle that face the sun's side (horizontal direction of `sun_vector`), so a backlit tree gets the warm edge on the
    side the light comes from. It is a material effect, used on near trees only. Built lazily so this module also
    imports outside Blender."""
    from .. import util
    m, n = util.material(name)
    attr = n.new("ShaderNodeVertexColor", layer_name="col")
    bsdf = n.new("ShaderNodeBsdfPrincipled", {"Base Color": attr.outputs["Color"], "Roughness": 0.92,
                                               "Specular IOR Level": 0.15})
    shader = bsdf.outputs[0]
    if translucency:
        warm = n.mix_rgb(1.0, attr.outputs["Color"], (1.6, 1.5, 0.7, 1.0), blend="MULTIPLY")
        tl = n.new("ShaderNodeBsdfTranslucent", {"Color": warm})
        shader = n.new("ShaderNodeMixShader", {0: translucency, 1: shader, 2: tl.outputs[0]}).outputs[0]
    if rim:
        sx, sy = rim["sun_vector"][0], rim["sun_vector"][1]
        k = (sx * sx + sy * sy) ** 0.5
        geo = n.new("ShaderNodeNewGeometry")
        facing = n.new("ShaderNodeLayerWeight", {"Blend": 0.5}).outputs["Facing"]
        side = n.new("ShaderNodeVectorMath", {0: geo.outputs["Normal"], 1: (sx / k, sy / k, 0.0)},
                     operation="DOT_PRODUCT").outputs["Value"]
        amount = n.math("MULTIPLY", n.math("POWER", facing, rim["power"]), n.math("MAXIMUM", side, 0.0))
        em = n.new("ShaderNodeEmission", {"Color": util.rgba(rim["color"]), "Strength": n.math("MULTIPLY", amount, rim["strength"])})
        shader = n.new("ShaderNodeAddShader", {0: shader, 1: em.outputs[0]}).outputs[0]
    out = n.new("ShaderNodeOutputMaterial")
    return m, n, shader, out
