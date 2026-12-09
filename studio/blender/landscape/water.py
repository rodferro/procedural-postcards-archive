"""Still lake surface: a large plane at z=0 with a glossy, slightly rippled water material.

Ripples are a bump from noise stretched along x, so reflections break into the horizontal streaks of the reference.
Reflection, Fresnel and the sky/terrain in it come from Cycles; nothing is painted."""
DEFAULTS = {
    "extent": [-30000, 30000, 0, 30000],
    "color": "#16323a",          # body colour seen where the reflection is weak (display sRGB)
    "roughness": 0.035,
    "ripple_scale": [0.06, 0.9], # noise frequency per metre along x and y: long, thin ripples
    "ripple_strength": 0.22,
    "ripple_detail": 3.0,
    # "bands": ripples laid out in perspective-corrected coordinates (x/y, 1/y**k), so they stay horizontal and
    # roughly even in screen space and grow toward the viewer; a second, longer noise tilts whole bands toward the
    # horizon, which reflects the brighter low sky as coherent light streaks.
    "style": "bump",
    "band_rows": 900.0,        # ripple frequency in 1/y units (higher: more, thinner rows)
    "band_width": 2.5,         # horizontal stretch of ripples (higher: longer streaks)
    "band_perspective": 0.85,  # k: 1 = constant screen size, < 1 = ripples grow toward the viewer
    "band_tilt": 0.05,         # ripple slope
    "streak_rows": 260.0,      # light streaks: frequency and how much of the surface they cover
    "streak_cover": 0.32,
    "streak_tilt": 0.05,
    "ripple_steps": 0,         # > 0: ripple slope quantised to this many flat levels (coherent reflected strips)
    "streak_width": 2.5,       # streak length relative to band_width
    "streak_threshold": None,  # streak where the streak noise (which spans roughly 0.3..0.7) exceeds this; when
                               # None, 1 - streak_cover is used, which in practice is above the noise's range (1A.1)
}


def build(params, rng, col, component):
    from .. import util
    import numpy as np
    p = dict(DEFAULTS); p.update(params)
    x0, x1, y0, y1 = p["extent"]
    verts = np.array([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]], float)
    me = util.mesh_data("water", verts, np.array([[0, 1, 2, 3]]))
    m, n = util.material("water")
    if p["style"] == "bands":
        normal, streak = _band_normal(n, p, rng)
        if util.AOVS:   # finishing pass: the streak mask, so a check can confirm the streaks are present
            n.new("ShaderNodeOutputAOV", {"Value": streak}, aov_name="streak")
        bsdf = n.new("ShaderNodeBsdfPrincipled", {"Base Color": util.rgba(p["color"]), "Roughness": p["roughness"],
                                                   "IOR": 1.333, "Normal": normal})
        n.put(bsdf.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
        me.materials.append(m)
        return util.obj("water", me, col, component, "water")
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping", {"Vector": tc.outputs["Object"],
                                     "Location": tuple(rng.uniform(-500, 500, 3)),
                                     "Scale": (p["ripple_scale"][0], p["ripple_scale"][1], 1.0)})
    nz = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": p["ripple_detail"],
                                      "Roughness": 0.55}, noise_dimensions="3D")
    bump = n.new("ShaderNodeBump", {"Height": nz.outputs["Fac"], "Strength": p["ripple_strength"], "Distance": 0.1})
    bsdf = n.new("ShaderNodeBsdfPrincipled", {"Base Color": util.rgba(p["color"]), "Roughness": p["roughness"],
                                               "IOR": 1.333, "Normal": bump.outputs[0]})
    out = n.new("ShaderNodeOutputMaterial")
    n.put(bsdf.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    return util.obj("water", me, col, component, "water")


def _band_normal(n, p, rng):
    geo = n.new("ShaderNodeNewGeometry")
    pos = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Position"]})
    y = n.math("MAXIMUM", pos.outputs["Y"], 1.0)
    u = n.math("DIVIDE", pos.outputs["X"], y)                                 # ~ screen x
    v = n.math("DIVIDE", 1.0, n.math("POWER", y, p["band_perspective"]))    # ~ screen rows from the horizon
    off = [float(o) for o in rng.uniform(-100, 100, 4)]

    def nz(rows, width, ox, oy, detail):
        vec = n.new("ShaderNodeCombineXYZ", {0: n.math("ADD", n.math("MULTIPLY", u, rows / width), ox),
                                             1: n.math("ADD", n.math("MULTIPLY", v, rows), oy), 2: 0.0})
        return n.new("ShaderNodeTexNoise", {"Vector": vec.outputs[0], "Scale": 1.0, "Detail": detail,
                                            "Roughness": 0.5}, noise_dimensions="3D").outputs["Fac"]

    ripple = n.math("SUBTRACT", nz(p["band_rows"], p["band_width"], off[0], off[1], p["ripple_detail"]), 0.5)
    from .. import noise
    if p["streak_threshold"] is not None:
        thr = noise.check_threshold(p["streak_threshold"], "water.streak_threshold")
    else:   # 1A.1/1A.2 recipes: kept for reproduction, reported because the streaks never appear
        thr = noise.check_threshold(1 - p["streak_cover"], "water (1 - streak_cover)", strict=False)
    if p["ripple_steps"]:
        k = p["ripple_steps"] * 2.5     # noise spans roughly 0.3..0.7: spread it over the steps first
        ripple = n.math("DIVIDE", n.math("ROUND", n.math("MULTIPLY", ripple, k)), k)
    streak = n.new("ShaderNodeMapRange", {"Value": nz(p["streak_rows"], p["band_width"] * p["streak_width"], off[2], off[3], 1.0),
                                          "From Min": thr - 0.02, "From Max": thr + 0.02},
                   clamp=True).outputs[0]
    # slope along y: + tilts the surface away from the camera, so it mirrors lower, brighter sky
    sy = n.math("ADD", n.math("MULTIPLY", ripple, 2 * p["band_tilt"]), n.math("MULTIPLY", streak, p["streak_tilt"]))
    vec = n.new("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", ripple, 0.2 * p["band_tilt"]), 1: sy, 2: 1.0})
    return n.new("ShaderNodeVectorMath", {0: vec.outputs[0]}, operation="NORMALIZE").outputs[0], streak
