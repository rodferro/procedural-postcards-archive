"""Reusable looks and placements (Phase 2, promoted unchanged from the mountain lake's scene.py).

Materials that turn generator geometry into a styled region (mountain rock and snow, forested hills, ground and
grass, pines), and the placement helpers that instance pines and canopy stands. Each takes its recipe sections as
arguments; nothing here knows a particular picture. `st` is the recipe's `style` section (None builds the
pre-1A.2 physically shaded look); `warm` is a `(sun_warm params, amount)` pair or None; `haze` the atmosphere."""
import numpy as np
from blender import util
from blender.noise import check_threshold as noise_check
from blender.assets import pine, canopy
from blender.environment import atmosphere, style
from blender.placement import scatter


def mountain_material(name, lk, st, sf, haze, warm=None):
    """Distant range: rock and snow by altitude and slope, patchy two-tone rock, aerial perspective. `lk` is the
    terrain look (`patch_scale`, `rock`, `rock_light`, `snow`, `snow_line_m`), `sf` the style section. Returns the
    material and the style's light-bake `shade` for the terrain generator (None without a style)."""
    m, n = util.material(name)
    geo = n.new("ShaderNodeNewGeometry")
    patches = n.new("ShaderNodeTexNoise", {"Scale": 1.0, "Detail": 2.0}, noise_dimensions="3D")
    mp = n.new("ShaderNodeMapping", {"Vector": geo.outputs["Position"], "Scale": (lk["patch_scale"],) * 3})
    n.put(mp.outputs[0], patches.inputs["Vector"])
    rock = n.mix_rgb(n.math("GREATER_THAN", patches.outputs["Fac"], 0.5), util.rgba(lk["rock"]), util.rgba(lk["rock_light"]))
    zz = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Position"]}).outputs["Z"]
    nz = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Normal"]}).outputs["Z"]
    snow = n.math("MULTIPLY", n.math("GREATER_THAN", n.math("ADD", zz, n.math("MULTIPLY", patches.outputs["Fac"], 250)),
                                     lk["snow_line_m"] + 125), n.math("GREATER_THAN", nz, 0.55))
    col = n.mix_rgb(snow, rock, util.rgba(lk["snow"]))
    shade = None
    if st:
        shade = {"light": st["light"], **sf["shade"]}
        v = n.math("ADD", style.terrain_light(n),
                   n.math("MULTIPLY", n.math("SUBTRACT", patches.outputs["Fac"], 0.5), sf.get("patch", 0.1)))
        rock_col = style.tones(n, v, sf["rock"], sf["stops"])
        if warm:   # rock only: the snowcap keeps its cool white
            rock_col = style.sun_warm(n, rock_col, v, *warm)
        col = n.mix_rgb(snow, rock_col, style.tones(n, v, sf["snow"], sf["snow_stops"]))
        shader = style.emit(n, col)
    else:
        shader = n.new("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": 1.0, "Specular IOR Level": 0.1}).outputs[0]
    atmosphere.apply(n, shader, n.new("ShaderNodeOutputMaterial"), haze)
    return m, shade


def patch_material(name, hk, st, sh_, haze, warm=None):
    """Ground covered in patches (forested hills, meadows): banded noise picks between flat tones, hazed with
    distance. `hk`: `patch_scale`, `depth_squash`, `forest`, `forest_light`; `sh_` the style section (`shade`,
    `patch`, `palette`, `stops`, optional `value_patches`: [{scale (1/m), squash, threshold, amount, detail,
    distortion}], flat steps of the light value from large noise, e.g. cloud shadows; optional `breakup`: {scale,
    squash, amount, detail, distortion} or a list of them, fine noise added to the light value so tone edges are ragged; optional
    `near_shade`: {near, far, amount}, the light value lowered by `amount` at `near` metres, fading out by `far`). Returns the material and the light-bake `shade`."""
    m, n = util.material(name)
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping", {"Vector": geo.outputs["Position"], "Scale": (hk["patch_scale"], hk["patch_scale"] * hk["depth_squash"], hk["patch_scale"] * 2.5)})
    pt = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": 3.0}, noise_dimensions="3D")
    # three flat tones in patches (dark stands, mid, sunlit crowns), no smooth gradients
    mid = tuple((a + b) / 2 for a, b in zip(util.rgba(hk["forest"]), util.rgba(hk["forest_light"])))
    col = n.ramp(pt.outputs["Fac"], [(0.0, util.rgba(hk["forest"])), (0.45, mid), (0.58, util.rgba(hk["forest_light"]))],
                 interpolation="CONSTANT")
    shade = None
    if st:
        shade = {"light": st["light"], **sh_["shade"]}
        v = n.math("ADD", style.terrain_light(n),
                   n.math("MULTIPLY", n.math("SUBTRACT", pt.outputs["Fac"], 0.5), sh_.get("patch", 0.2)))
        bks = sh_.get("breakup") or []   # Phase 2: fine noise on the light value, so tone edges are ragged and clustered
        for bk in (bks if isinstance(bks, list) else [bks]):
            mb = n.new("ShaderNodeMapping", {"Vector": geo.outputs["Position"],
                                             "Scale": (bk["scale"], bk["scale"] * bk.get("squash", 1.0), bk["scale"])})
            nb = n.new("ShaderNodeTexNoise", {"Vector": mb.outputs[0], "Scale": 1.0, "Detail": bk.get("detail", 3.0),
                                              "Distortion": bk.get("distortion", 0.0)}, noise_dimensions="3D")
            v = n.math("ADD", v, n.math("MULTIPLY", n.math("SUBTRACT", nb.outputs["Fac"], 0.5), bk["amount"]))
        ns_ = sh_.get("near_shade")   # Phase 2: the ground darkens toward the camera (a darker foreground band)
        if ns_:
            dist = n.new("ShaderNodeCameraData").outputs["View Distance"]
            k = n.new("ShaderNodeMapRange", {"Value": dist, "From Min": ns_["near"], "From Max": ns_["far"],
                                             "To Min": ns_["amount"], "To Max": 0.0}).outputs[0]
            v = n.math("SUBTRACT", v, k)
        for lp in sh_.get("value_patches", []):   # Phase 2: cloud shadows (amount > 0) or sunlit patches (< 0)
            mv = n.new("ShaderNodeMapping", {"Vector": geo.outputs["Position"],
                                             "Scale": (lp["scale"], lp["scale"] * lp.get("squash", 1.0), 0.0)})
            nv = n.new("ShaderNodeTexNoise", {"Vector": mv.outputs[0], "Scale": 1.0, "Detail": lp.get("detail", 2.0),
                                              "Distortion": lp.get("distortion", 0.0)}, noise_dimensions="3D")
            on = n.math("GREATER_THAN", nv.outputs["Fac"], noise_check(lp["threshold"], "value_patches.threshold"))
            v = n.math("SUBTRACT", v, n.math("MULTIPLY", on, lp["amount"]))
        col = style.tones(n, v, sh_["palette"], sh_["stops"])
        if warm:
            col = style.sun_warm(n, col, v, *warm)
        shader = style.emit(n, col)
    else:
        shader = n.new("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": 1.0, "Specular IOR Level": 0.1}).outputs[0]
    atmosphere.apply(n, shader, n.new("ShaderNodeOutputMaterial"), haze)
    return m, shade


def ground_materials(b, st, warm_grass=None, warm_stones=None, prefix="bank"):
    """Near ground: soil (optionally in soil/moss patches), grass blades, stones. `b` holds the physical colours
    (`soil`, `moss`, `grass`, `specular`); `st` the style (`bank`, `grass`, `stones`). Returns (soil, grass,
    stones or None) materials."""
    gm, n = util.material(f"{prefix}_soil")
    soil = util.rgba(b["soil"])
    if "moss" in b:   # dark ground in patches of soil and moss
        mp = n.new("ShaderNodeMapping", {"Vector": n.new("ShaderNodeTexCoord").outputs["Object"], "Scale": (0.6, 1.2, 1.0)})
        pt = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": 2.0}, noise_dimensions="3D")
        soil = n.mix_rgb(n.math("GREATER_THAN", pt.outputs["Fac"], 0.5), soil, util.rgba(b["moss"]))
    stm = None
    if st:   # flat ground tones in patches (the soil/moss pattern picks between two authored colours)
        sb = st["bank"]
        soil = util.rgba(sb["soil"])
        if "moss" in b:
            soil = n.mix_rgb(n.math("GREATER_THAN", pt.outputs["Fac"], 0.5), soil, util.rgba(sb["moss"]))
        n.put(style.emit(n, soil), n.new("ShaderNodeOutputMaterial").inputs["Surface"])
        grm, n, shader, out = style.foliage_material("grass", st["grass"], st["light"], warm=warm_grass)
        n.put(shader, out.inputs["Surface"])
        if st.get("stones"):
            stm, n, shader, out = style.foliage_material("stones", st["stones"], st["light"], warm=warm_stones)
            n.put(shader, out.inputs["Surface"])
    else:
        bsdf = n.new("ShaderNodeBsdfPrincipled", {"Base Color": soil, "Roughness": 1.0,
                                                   "Specular IOR Level": b.get("specular", 0.5)})
        n.put(bsdf.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
        grm, n = util.material("grass")
        vc = n.new("ShaderNodeVertexColor", layer_name="col")
        c = n.mix_rgb(1.0, util.rgba(b["grass"]), vc.outputs["Color"], blend="MULTIPLY")
        bsdf = n.new("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 0.9})
        tl = n.new("ShaderNodeBsdfTranslucent", {"Color": n.mix_rgb(1.0, c, (1.5, 1.4, 0.6, 1), blend="MULTIPLY")})
        mix = n.new("ShaderNodeMixShader", {0: 0.3, 1: bsdf.outputs[0], 2: tl.outputs[0]})  # backlit blades glow
        n.put(mix.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return gm, grm, stm


def pine_material(name, st, sf, haze, warm=None, rim=None, translucency=None):
    """Styled pine foliage (`sf` the style section) or, without a style, the physical pine material."""
    if st:
        m, n, shader, out = style.foliage_material(name, sf, st["light"], warm=warm, rim=rim)
    elif translucency is None:
        m, n, shader, out = pine.material(name, rim=rim)
    else:
        m, n, shader, out = pine.material(name, translucency=translucency, rim=rim)
    atmosphere.apply(n, shader, out, haze)
    return m


def pine_rows(sh, vm, g, material, ground_z, col, component, stats, name="pine", min_z=-0.3):
    """Rows of small pines along bands in depth, instanced from a pool of variants. `sh`: `variants`,
    `nominal_height`, `width_range`, `pine`, `representation`, `x_range`, `rows` ([{name, y, spacing,
    density_scale, threshold, height}]), optional `vary` ({pine parameter: [lo, hi]}, drawn per variant; integer
    bounds draw integers). Trees whose ground is below `min_z` are skipped. Returns the tree count."""
    pool = []
    for i in range(sh["variants"]):
        params = {**vm, **sh["pine"], "height": sh["nominal_height"], "width": float(g.uniform(*sh["width_range"]))}
        for k, (lo, hi) in sorted((sh.get("vary") or {}).items()):   # per-variant shape variety (Phase 2)
            params[k] = int(g.integers(lo, hi + 1)) if isinstance(lo, int) and isinstance(hi, int) else float(g.uniform(lo, hi))
        make = pine.silhouette if sh.get("representation") == "silhouette" else pine.generate
        geo_ = make(params, np.random.default_rng(g.integers(1, 2**63)))
        me = util.mesh_data(f"{name}_far_{i:02d}", geo_["verts"], geo_["faces"], geo_["colors"])
        me.materials.append(material)
        pool.append(me)
    count = 0
    for row in sh["rows"]:
        xs, ys, vig, bst = scatter.band(g, sh["x_range"], row["y"], row["spacing"], row["density_scale"], row["threshold"])
        stats[f"{component.split('.')[-1]}_{row['name']}"] = bst
        lo, hi = row["height"]
        for x, y, v in zip(xs, ys, vig):
            h = lo + (hi - lo) * v * g.uniform(0.75, 1.0)
            z = float(ground_z(x, y)) - 0.4
            if z < min_z:  # e.g. never in the water
                continue
            variant = pool[int(g.integers(len(pool)))]   # draw order kept from 1A: variant, then yaw
            yaw = float(g.uniform(0, 6.283))
            if sh.get("representation") == "silhouette":   # cards face the camera, with a little jitter
                yaw = float(np.arctan2(-x, y)) + (yaw - 3.1415) * 0.08
            util.obj(f"{name}_{row['name']}_{count:04d}", variant, col, component,
                     "tree_far", location=(x, y, z), rotation_z=yaw, scale=h / sh["nominal_height"])
            count += 1
    return count


def screen_pines(trees, vm, g, frame, base, material, col, component, stats, name="pine_near", role="tree_near",
                 key="framing"):
    """Pines placed and sized in screen terms: each `{distance, screen_x, top, pine}` stands at `base` height,
    reaching `top` of the frame. Returns the objects."""
    objs = []
    for i, f in enumerate(trees):
        D = f["distance"]
        x = frame.x(f["screen_x"], D)
        height = frame.z(f["top"], D) - base
        params = {**vm, **f["pine"], "height": height, "detail": 1}   # a tree's own colours override the shared ones
        geo_ = pine.generate(params, np.random.default_rng(g.integers(1, 2**63)))
        me = util.mesh_data(f"{name}_{i}", geo_["verts"], geo_["faces"], geo_["colors"])
        me.materials.append(material)
        objs.append(util.obj(f"{name}_{i}", me, col, component, role,
                             location=(x, D, base), rotation_z=float(g.uniform(0, 6.283))))
        stats[f"{key}_{i}"] = {"height_m": round(height, 2), "faces": int(len(geo_["faces"]))}
    return objs


def silhouette_forest(f, vm, g, frame, ground_z, material, col, component="vegetation.forest", name="forest"):
    """Forest of many silhouette pines (a few variants, merged into one mesh) in clumps with clearings."""
    variants = [pine.silhouette({**vm, **f["pine"], "height": f["nominal_height"], "width": float(g.uniform(*f["width_range"]))},
                                np.random.default_rng(g.integers(1, 2**63))) for _ in range(f["variants"])]
    x, y, vig, st = scatter.area(g, frame, f["y_range"], f["spacing"], f["spacing_growth"], f["density_scale"],
                                 f["threshold"], f.get("clearing_scale"), f.get("clearing_threshold", 0.0))
    z = ground_z(x, y)
    ok = z > f["min_ground"]
    x, y, z, vig = x[ok], y[ok], z[ok], vig[ok]
    lo, hi = f["height"]
    h = lo + (hi - lo) * (0.35 + 0.65 * vig) * g.uniform(0.7, 1.0, len(x))
    which = g.integers(0, len(variants), len(x))
    # the cards face the camera; small yaw jitter keeps their lit/shaded halves from lining up
    yaws = np.arctan2(-x, y) + g.normal(0, 0.25, len(x))
    tint = 1 + g.normal(0, f["tint_jitter"], len(x))
    warm = g.random(len(x)) < f.get("light_fraction", 0.0)         # a few lighter crowns (larches, sunlit tops)
    tints = np.stack([tint * np.where(warm, 1.35, 1), tint * np.where(warm, 1.25, 1), tint * np.where(warm, 0.95, 1)], 1)
    V, F, C = util.merged_instances(variants, which, np.stack([x, y, z - 0.5], 1), yaws, h / f["nominal_height"], tints)
    me = util.mesh_data(name, V, F, C)
    me.materials.append(material)
    util.obj(name, me, col, component, "tree_far")
    st.update(trees=int(len(x)), triangles=int(len(F)))
    return st


def canopy_forest(c, g, frame, ground_z, material, col, component="vegetation.forest", name="canopy"):
    """Distant forest as canopy stands: fewer, larger shapes sized in target pixels, in clumps with clearings."""
    x, y, vig, stats = scatter.area(g, frame, c["y_range"], c["spacing"], c["spacing_growth"], c["density_scale"],
                                    c["threshold"], c.get("clearing_scale"), c.get("clearing_threshold", 0.0))
    z = ground_z(x, y)
    ok = z > c.get("min_ground", 2.0)
    x, y, z, vig = x[ok], y[ok], z[ok], vig[ok]
    mpp = frame.k * y / c.get("ref_width_px", 320)     # metres per target pixel at each stand's depth
    mpp = mpp * (0.75 + 0.35 * vig)                     # bigger stands inside the clumps
    V, F, C = canopy.build_stands(c["stand"], g, x, y, z - 0.3 * mpp, mpp, util.srgb(c["stand"].get("foliage", "#43774a")))
    me = util.mesh_data(name, V, F, C)
    me.materials.append(material)
    util.obj(name, me, col, component, "tree_far")
    stats.update(stands=int(len(x)), triangles=int(len(F)))
    return stats
