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
    "wander": 0.6,               # metres of noise bend added to the spline...
    "wander_scale": 25.0,        # ...over this length along the path
    "edge": 0.18,                # ragged edges: share of the half-width...
    "edge_scale": 1.2,           # ...varying over this length (metres, grows with distance)
    "step": 0.15,                # sample spacing along the path at the near end (metres)...
    "step_growth": 0.006,        # ...growing by this much per metre of depth (constant spacing on screen)
    "lift": [0.03, 0.0015],      # height above the ground: metres + metres per metre of depth (no z-fighting far away)
    "centre": 1.25,              # vertex-colour lightness of the worn centre...
    "rim": 0.7,                  # ...and of the edges (the material's tones pick them up)
    "foliage": "#ffffff",        # reference colour for the vertex colours (as in the foliage materials)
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
    half = 0.5 * p["width"] * (1 - noise.smoothstep(a, b, u))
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


def build(params, rng, col, component, material, grounds):
    """Returns (object, inside(x, y) -> bool array, stats)."""
    from .. import util
    p = resolve(params)
    seed = int(rng.integers(1, 2**31))
    C, N, S, hl, hr = centreline(p, seed)
    # five columns across: edge, between, centre, between, edge
    across = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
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
    lum = np.interp(np.abs(across), [0, 1], [p["centre"], p["rim"]])
    wear = 0.85 + 0.3 * noise.value1(S / 3.0, seed + 21)          # patches of more and less worn ground
    colors = (lum[None, :] * wear[:, None])[..., None] * np.asarray(ref)[None, None, :]
    me = util.mesh_data("path", verts, faces, colors.reshape(-1, 3))
    me.materials.append(material)
    o = util.obj("path", me, col, component, "bank")
    return o, _inside_fn(C, hl, hr), {"samples": int(len(C)), "length_m": round(float(S[-1]), 1)}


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
