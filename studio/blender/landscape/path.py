"""Winding path: a ribbon of worn ground draped over the ground meshes (Phase 2).

Landscape generator in world coordinates. The centreline is a Catmull-Rom spline through the scene's control points
(the scene chooses them, usually in screen terms), bent by low-frequency noise; the ribbon has ragged edges and a
worn centre (vertex colours: lighter middle, darker edges), and narrows to nothing at its far end. It is laid onto
the given ground objects by ray casting (BVH trees from their meshes), so it fits any ground generator without
changing it. `inside(x, y)` tells whether a point is on the path (for clearing grass and placing flowers), and
`carve()` removes the faces of other objects that stand on it."""
import numpy as np
from .. import noise

DEFAULTS = {
    "points": [[0.0, 6.0], [0.0, 200.0]],   # control points [x, y] in metres, from near to far
    "width": 1.4,                # metres across at the near end
    "taper": [0.75, 1.0],        # width narrows to zero over this share of the length (a path running out of sight)
    "narrow": 1.0,               # width multiplier reached at the far end (linear along the path), on top of perspective
    "wander": 0.6,               # metres of noise bend added to the spline...
    "wander_scale": 25.0,        # ...over this length along the path
    "edge": 0.18,                # ragged edges: share of the half-width...
    "edge_scale": 1.2,           # ...varying over this length (metres, grows with distance)
    "step": 0.15,                # sample spacing along the path at the near end (metres)...
    "step_growth": 0.006,        # ...growing by this much per metre of depth (constant spacing on screen)
    "lift": [0.03, 0.0015],      # height above the ground: metres + metres per metre of depth (no z-fighting far away)
    "centre": 1.25,              # vertex-colour lightness of the worn centre...
    "rim": 0.7,                  # ...and of the edges (the material's tones pick them up)
    "columns": 5,                # vertex columns across the ribbon (more lets the wear pattern wander)
    "centre_wander": 0.0,        # the worn centre drifts side to side by this share of the half-width...
    "centre_scale": 4.0,         # ...over this length (metres)
    "mottle": 0.0,               # per-vertex wear noise (lightness units): breaks up parallel tone bands
    "mottle_scale": 0.6,         # metres
    "foliage": "#ffffff",        # reference colour for the vertex colours (as in the foliage materials)
    "role": "bank",              # the ribbon's role (a scene may declare its own, e.g. "path", in recipe "roles")
    "stones": None,              # {"per_m", "size": [min, max], "offset": [min, max] metres beyond the edge, "squash",
                                 #  "jitter", "until": share of the length}: small rocks alongside the path
}


def resolve(params):
    p = dict(DEFAULTS)
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"path: unknown parameters {sorted(unknown)}")
    p.update(params)
    return p


def _spline(points, n):
    """Catmull-Rom through the points (end points repeated), n samples per segment."""
    P = np.asarray(points, float)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2][None])
    return np.vstack(out)


def centreline(p, seed):
    """Samples along the path: positions (N, 2), arc length (N,), half-widths left and right (N,)."""
    dense = _spline(p["points"], 400)
    seg = np.hypot(*np.diff(dense, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    # resample so the spacing grows with depth (about constant on screen)
    out_s, cur = [0.0], 0.0
    while cur < s[-1]:
        y = np.interp(cur, s, dense[:, 1])
        cur += p["step"] + p["step_growth"] * max(y, 0.0)
        out_s.append(min(cur, s[-1]))
    S = np.array(out_s)
    C = np.stack([np.interp(S, s, dense[:, 0]), np.interp(S, s, dense[:, 1])], 1)
    T = np.gradient(C, axis=0)
    T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    C = C + N * (p["wander"] * 2 * (noise.value1(S / p["wander_scale"], seed) - 0.5))[:, None]
    u = S / S[-1]
    a, b = p["taper"]
    half = 0.5 * p["width"] * (1 - noise.smoothstep(a, b, u)) * (1 + (p["narrow"] - 1) * u)
    esc = p["edge_scale"] * (1 + C[:, 1] / 60.0)          # raggedness keeps a similar size on screen
    hl = half * (1 + p["edge"] * 2 * (noise.value1(S / esc, seed + 7) - 0.5))
    hr = half * (1 + p["edge"] * 2 * (noise.value1(S / esc, seed + 13) - 0.5))
    return C, N, S, hl, hr


def _bvh(objs):
    from mathutils.bvhtree import BVHTree
    trees = []
    for o in objs:
        me = o.data
        V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        M = np.array(o.matrix_world)
        V = V @ M[:3, :3].T + M[:3, 3]
        polys = [tuple(pl.vertices) for pl in me.polygons]
        trees.append(BVHTree.FromPolygons([tuple(v) for v in V], polys))
    return trees


def drape(trees, xy, top=5000.0):
    """Ground height under each point: the highest hit of a downward ray over the given BVH trees (nan if none)."""
    from mathutils import Vector
    z = np.full(len(xy), np.nan)
    down = Vector((0, 0, -1))
    for i, (x, y) in enumerate(xy):
        for t in trees:
            hit = t.ray_cast(Vector((x, y, top)), down)[0]
            if hit is not None and not hit.z <= z[i]:
                z[i] = hit.z
    return z


def ground_sampler(objs):
    """Height of the given ground meshes under (x, y): for placing things on any ground generator's surface."""
    trees = _bvh(objs)
    return lambda x, y: drape(trees, np.stack([np.atleast_1d(x), np.atleast_1d(y)], 1))


def build(params, rng, col, component, material, grounds, stone_mat=None):
    """Returns (object, inside(x, y) -> bool array, stats)."""
    from .. import util
    p = resolve(params)
    seed = int(rng.integers(1, 2**31))
    C, N, S, hl, hr = centreline(p, seed)
    # five columns across: edge, between, centre, between, edge
    across = np.linspace(-1.0, 1.0, p["columns"])
    half = np.where(across[None, :] < 0, hl[:, None], hr[:, None]) * np.abs(across)[None, :] * np.sign(across)[None, :]
    XY = C[:, None, :] + N[:, None, :] * half[..., None]
    trees = _bvh(grounds)
    Z = drape(trees, XY.reshape(-1, 2)).reshape(XY.shape[:2])
    Z = np.where(np.isnan(Z), np.nanmin(Z), Z) + p["lift"][0] + p["lift"][1] * XY[..., 1]
    verts = np.concatenate([XY, Z[..., None]], -1).reshape(-1, 3)
    k = len(across)
    i = (np.arange(len(C) - 1)[:, None] * k + np.arange(k - 1)[None, :]).ravel()
    faces = np.stack([i, i + 1, i + k + 1, i + k], 1)
    ref = util.srgb(p["foliage"])
    cw = p["centre_wander"] * 2 * (noise.value1(S / p["centre_scale"], seed + 31) - 0.5)   # where the wear runs
    lum = np.interp(np.clip(np.abs(across[None, :] - cw[:, None]), 0, 1), [0, 1], [p["centre"], p["rim"]])
    lum = np.where(np.abs(across)[None, :] >= 1, p["rim"], lum)   # the outer edges stay dark
    wear = 0.85 + 0.3 * noise.value1(S / 3.0, seed + 21)          # patches of more and less worn ground
    if p["mottle"]:
        ms = p["mottle_scale"] * (1 + C[:, 1] / 60.0)
        mot = noise.fbm2(S[:, None] / ms[:, None], across[None, :] * 1.7, seed + 41, 2) - 0.5
        lum = lum + p["mottle"] * 2 * mot
    colors = (lum * wear[:, None])[..., None] * np.asarray(ref)[None, None, :]
    me = util.mesh_data("path", verts, faces, colors.reshape(-1, 3))
    me.materials.append(material)
    o = util.obj("path", me, col, component, p["role"])
    stats = {"samples": int(len(C)), "length_m": round(float(S[-1]), 1)}
    if p["stones"] and stone_mat is not None:   # drawn last, so paths without stones keep their random stream
        stats["stones"] = _stones(p["stones"], rng, C, N, S, hl, hr, trees, util, col, component, stone_mat)
    return o, _inside_fn(C, hl, hr), stats


def _stones(st, rng, C, N, S, hl, hr, trees, util, col, component, material):
    """Small faceted rocks just beyond the path's edges (the rock mesh is the bank generator's: a jittered, squashed
    8x4 ring sphere, sunk into the ground), denser near the camera."""
    until = st.get("until", 0.6) * S[-1]
    ns = int(until * st["per_m"])
    seg, ring = 8, 4
    V, F, Cc = [], [], []
    for _ in range(ns):
        s_ = float(until * (1 - rng.power(1.6)))          # skewed toward the near end
        j = int(np.searchsorted(S, s_))
        j = min(j, len(S) - 1)
        side = 1.0 if rng.random() < 0.5 else -1.0
        r = float(rng.uniform(*st["size"])) / 2 * (1 + C[j, 1] / 80.0)    # a little larger far away, to stay visible
        off = (hr[j] if side > 0 else hl[j]) + float(rng.uniform(*st["offset"])) + r * 0.5
        x, y = C[j] + N[j] * side * off
        z0 = float(drape(trees, np.array([[x, y]]))[0])
        if np.isnan(z0):
            continue
        th = np.linspace(0, 2 * np.pi, seg, endpoint=False) + rng.uniform(0, 1)
        ph = np.linspace(0.1, 0.8, ring) * np.pi / 2
        rr = 1 + rng.uniform(-st["jitter"], st["jitter"], (ring, seg))
        vx = r * np.cos(ph)[:, None] * np.cos(th)[None] * rr
        vy = r * np.cos(ph)[:, None] * np.sin(th)[None] * rr * 0.8
        vz = r * st["squash"] * np.sin(ph)[:, None] * np.ones(seg)[None] * rr
        top = np.array([[0.0, 0.0, r * st["squash"]]])
        v = np.concatenate([np.stack([vx, vy, vz], -1).reshape(-1, 3), top]) + [x, y, z0 - 0.25 * r * st["squash"]]
        base = sum(len(a) for a in V)
        f = [[a * seg + b, a * seg + (b + 1) % seg, a * seg + (b + 1) % seg + seg] for a in range(ring - 1) for b in range(seg)]
        f += [[a * seg + b, a * seg + (b + 1) % seg + seg, a * seg + b + seg] for a in range(ring - 1) for b in range(seg)]
        f += [[(ring - 1) * seg + b, (ring - 1) * seg + (b + 1) % seg, ring * seg] for b in range(seg)]
        V.append(v); F.append(np.array(f) + base)
        Cc.append(np.full((len(v), 3), float(rng.uniform(0.85, 1.15))))
    if not V:
        return 0
    me = util.mesh_data("path_stones", np.concatenate(V), np.concatenate(F), np.concatenate(Cc))
    me.materials.append(material)
    util.obj("path_stones", me, col, component, "rock")
    return len(V)


def _inside_fn(C, hl, hr, margin=0.0):
    from mathutils.kdtree import KDTree
    kd = KDTree(len(C))
    for j, (x, y) in enumerate(C):
        kd.insert((x, y, 0.0), j)
    kd.balance()
    reach = np.maximum(hl, hr)

    def inside(x, y, margin=margin):
        x, y = np.atleast_1d(x), np.atleast_1d(y)
        out = np.zeros(len(x), bool)
        for q in range(len(x)):
            _, j, d = kd.find((x[q], y[q], 0.0))
            out[q] = d <= reach[j] + margin
        return out
    return inside


def carve(objs, inside, margin=0.05):
    """Remove the faces of `objs` (grass, stones) whose centre stands on the path; whole objects (one stone each)
    are removed when their origin is on it. Returns the number of faces and objects removed."""
    import bpy, bmesh
    faces = removed = 0
    for o in objs:
        if o is None:
            continue
        if len(o.data.polygons) < 200:   # a small object (a stone): judged by its origin
            if inside(o.location.x, o.location.y, margin)[0]:
                bpy.data.objects.remove(o)
                removed += 1
            continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        cen = np.array([f.calc_center_median()[:2] for f in bm.faces])
        on = inside(cen[:, 0], cen[:, 1], margin) if len(cen) else np.zeros(0, bool)
        bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, on) if k], context="FACES")
        bm.to_mesh(o.data); bm.free()
        faces += int(on.sum())
    return {"faces_removed": faces, "objects_removed": removed}
