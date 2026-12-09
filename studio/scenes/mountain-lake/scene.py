"""Mountain lake composition: turns recipe.json into a Blender scene using the Studio generators.

This file is the only place that knows about this picture: where the peak goes, how far the shore is, which pines
frame it. Generators get parameters and their own random stream; nothing here draws geometry itself."""
import numpy as np
import bpy
from lib.streams import resolve
from blender import util
from blender.assets import pine, canopy
from blender.landscape import terrain, bank, water
from blender.environment import sky, atmosphere, clouds, style
from blender.placement.frame import Frame
from blender.placement import scatter

STREAMS = ["terrain.far_range", "terrain.hills", "landscape.bank", "landscape.water", "environment.clouds",
           "vegetation.shoreline", "vegetation.framing", "vegetation.forest"]


def build(scene, r):
    seeds = {s: resolve(r, s) for s in STREAMS}
    rng = {s: np.random.default_rng(v) for s, v in seeds.items()}
    frame = Frame(r["camera"])
    from blender import runtime
    runtime.camera(scene, r["camera"], frame)
    env = util.collection("environment")
    land = util.collection("landscape")
    veg = util.collection("vegetation")
    info = {"seeds": seeds, "stats": {}}

    info["sun"] = sky.build(r["sky"], env, "environment.sky")
    clouds.build(r["clouds"], frame, rng["environment.clouds"], env, "environment.clouds")
    water.build(r["water"], rng["landscape.water"], land, "landscape.water")
    haze = r["atmosphere"]
    st = r.get("style")    # 1A.2 stylised shading study; without it the scene is built exactly as in 1A.1
    if st:
        info["style"] = _style_setup(scene, st, info["sun"])
        haze = {**haze, **st.get("atmosphere", {})}

    # far range: rock and snow by altitude and slope, patchy two-tone rock, aerial perspective
    lk = r["terrain"]["far_range_look"]
    m, n = util.material("far_range")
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
    far_params = r["terrain"]["far_range"]
    if st:
        sf = st["far_range"]
        far_params = {**far_params, "shade": {"light": st["light"], **sf["shade"]}}
        v = n.math("ADD", style.terrain_light(n, st["light"], st["mode"], st.get("eevee_scale", 4.0)),
                   n.math("MULTIPLY", n.math("SUBTRACT", patches.outputs["Fac"], 0.5), sf.get("patch", 0.1)))
        col = n.mix_rgb(snow, style.tones(n, v, sf["rock"], sf["stops"]), style.tones(n, v, sf["snow"], sf["snow_stops"]))
        shader = style.emit(n, col)
    else:
        shader = n.new("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": 1.0, "Specular IOR Level": 0.1}).outputs[0]
    atmosphere.apply(n, shader, n.new("ShaderNodeOutputMaterial"), haze)
    _, _, stats = terrain.build(far_params, rng["terrain.far_range"], "far_range", land,
                                "terrain.far_range", "mountain", m)
    info["stats"]["far_range"] = stats

    # hills: forest-covered, in two-tone patches (the reference's banded fbm), hazed with distance
    hk = r["terrain"]["hills_look"]
    m, n = util.material("hills")
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping", {"Vector": geo.outputs["Position"], "Scale": (hk["patch_scale"], hk["patch_scale"] * hk["depth_squash"], hk["patch_scale"] * 2.5)})
    pt = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": 3.0}, noise_dimensions="3D")
    # three flat tones in patches (dark stands, mid, sunlit crowns), no smooth gradients
    mid = tuple((a + b) / 2 for a, b in zip(util.rgba(hk["forest"]), util.rgba(hk["forest_light"])))
    col = n.ramp(pt.outputs["Fac"], [(0.0, util.rgba(hk["forest"])), (0.45, mid), (0.58, util.rgba(hk["forest_light"]))],
                 interpolation="CONSTANT")
    hill_params = r["terrain"]["hills"]
    if st:
        sh_ = st["hills"]
        hill_params = {**hill_params, "shade": {"light": st["light"], **sh_["shade"]}}
        v = n.math("ADD", style.terrain_light(n, st["light"], st["mode"], st.get("eevee_scale", 4.0)),
                   n.math("MULTIPLY", n.math("SUBTRACT", pt.outputs["Fac"], 0.5), sh_.get("patch", 0.2)))
        shader = style.emit(n, style.tones(n, v, sh_["palette"], sh_["stops"]))
    else:
        shader = n.new("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": 1.0, "Specular IOR Level": 0.1}).outputs[0]
    atmosphere.apply(n, shader, n.new("ShaderNodeOutputMaterial"), haze)
    _, hill_z, stats = terrain.build(hill_params, rng["terrain.hills"], "hills", land, "terrain.hills", "hill", m)
    info["stats"]["hills"] = stats

    # near bank and grass
    b = r["bank"]
    gm, n = util.material("bank_soil")
    soil = util.rgba(b["soil"])
    if "moss" in b:   # dark ground in patches of soil and moss
        mp = n.new("ShaderNodeMapping", {"Vector": n.new("ShaderNodeTexCoord").outputs["Object"], "Scale": (0.6, 1.2, 1.0)})
        pt = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": 2.0}, noise_dimensions="3D")
        soil = n.mix_rgb(n.math("GREATER_THAN", pt.outputs["Fac"], 0.5), soil, util.rgba(b["moss"]))
    if st:   # flat ground tones in patches (the soil/moss pattern picks between two authored colours)
        sb = st["bank"]
        soil = util.rgba(sb["soil"])
        if "moss" in b:
            soil = n.mix_rgb(n.math("GREATER_THAN", pt.outputs["Fac"], 0.5), soil, util.rgba(sb["moss"]))
        n.put(style.emit(n, soil), n.new("ShaderNodeOutputMaterial").inputs["Surface"])
        grm, n, shader, out = style.foliage_material("grass", st["grass"], st["mode"], st["light"])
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
    bank_params = {k: v for k, v in b.items() if k not in ("soil", "grass", "moss")}
    _, grass_obj, stats = bank.build(bank_params, rng["landscape.bank"], land, "landscape.bank", gm, grm)
    info["stats"]["bank"] = stats

    # one pine material for every tree; haze comes from distance, so near and far trees share it
    if st:
        pm, n, shader, out = style.foliage_material("pine", st["shoreline"], st["mode"], st["light"])
    else:
        pm, n, shader, out = pine.material("pine")
    atmosphere.apply(n, shader, out, haze)
    vm = r["vegetation"]["material"]

    # shoreline: rows of small low-detail pines, instanced from a pool of variants
    sh = r["vegetation"]["shoreline"]
    g = rng["vegetation.shoreline"]
    pool = []
    for i in range(sh["variants"]):
        params = {**vm, **sh["pine"], "height": sh["nominal_height"], "width": float(g.uniform(*sh["width_range"]))}
        make = pine.silhouette if sh.get("representation") == "silhouette" else pine.generate
        geo_ = make(params, np.random.default_rng(g.integers(1, 2**63)))
        me = util.mesh_data(f"pine_far_{i:02d}", geo_["verts"], geo_["faces"], geo_["colors"])
        me.materials.append(pm)
        pool.append(me)
    count = 0
    for row in sh["rows"]:
        xs, ys, vig, bst = scatter.band(g, sh["x_range"], row["y"], row["spacing"], row["density_scale"], row["threshold"])
        info["stats"][f"shoreline_{row['name']}"] = bst
        lo, hi = row["height"]
        for x, y, v in zip(xs, ys, vig):
            h = lo + (hi - lo) * v * g.uniform(0.75, 1.0)
            z = float(hill_z(x, y)) - 0.4
            if z < -0.3:  # never in the water
                continue
            variant = pool[int(g.integers(len(pool)))]   # draw order kept from 1A: variant, then yaw
            yaw = float(g.uniform(0, 6.283))
            if sh.get("representation") == "silhouette":   # cards face the camera, with a little jitter
                yaw = float(np.arctan2(-x, y)) + (yaw - 3.1415) * 0.08
            util.obj(f"pine_{row['name']}_{count:04d}", variant, veg, "vegetation.shoreline",
                     "tree_far", location=(x, y, z), rotation_z=yaw, scale=h / sh["nominal_height"])
            count += 1
    info["stats"]["shoreline_trees"] = count

    if st and st.get("canopy"):   # distant forest as canopy stands instead of individual trees
        fm, n, shader, out = style.foliage_material("canopy", st["canopy"]["material"], st["mode"], st["light"])
        atmosphere.apply(n, shader, out, haze)
        info["stats"]["canopy"] = _canopy(st["canopy"], rng["vegetation.forest"], frame, hill_z, fm, veg)
    elif r["vegetation"].get("forest"):
        if st:
            fm, n, shader, out = style.foliage_material("forest", st["forest"], st["mode"], st["light"])
        else:
            fm, n, shader, out = pine.material("forest", translucency=0.0)   # thousands of tiny trees: plain and cheap
        atmosphere.apply(n, shader, out, haze)
        info["stats"]["forest"] = _forest(r, rng["vegetation.forest"], frame, hill_z, fm, veg)

    # framing pines on the near bank, placed and sized in screen terms
    framing_objs = []
    g = rng["vegetation.framing"]
    near_mat = pm
    if st:
        rim = st.get("rim") and dict(st["rim"], sun_vector=info["sun"]["sun_vector"])
        near_mat, n, shader, out = style.foliage_material("pine_near", st["framing"], st["mode"], st["light"], rim=rim)
        atmosphere.apply(n, shader, out, haze)
    elif r.get("rim"):   # near trees get their own material with the stylised rim on the sun's side
        near_mat, n, shader, out = pine.material("pine_near", translucency=r["rim"].get("translucency", 0.18),
                                                 rim=dict(r["rim"], sun_vector=info["sun"]["sun_vector"]))
        atmosphere.apply(n, shader, out, haze)
    for i, f in enumerate(r["vegetation"]["framing"]):
        D = f["distance"]
        x = frame.x(f["screen_x"], D)
        base = b["top_z"] - 0.3
        height = frame.z(f["top"], D) - base
        params = {**vm, **f["pine"], "height": height, "detail": 1}   # a tree's own colours override the shared ones
        geo_ = pine.generate(params, np.random.default_rng(g.integers(1, 2**63)))
        me = util.mesh_data(f"pine_near_{i}", geo_["verts"], geo_["faces"], geo_["colors"])
        me.materials.append(near_mat)
        framing_objs.append(util.obj(f"pine_near_{i}", me, veg, "vegetation.framing", "tree_near",
                                     location=(x, D, base), rotation_z=float(g.uniform(0, 6.283))))
        info["stats"][f"framing_{i}"] = {"height_m": round(height, 2), "faces": int(len(geo_["faces"]))}
    return info


def _forest(r, g, frame, hill_z, material, col):
    """Hill forest: tens of thousands of silhouette pines (a few variants, merged into one mesh) in clumps with
    clearings, over the canopy-coloured hill material that fills the gaps between them."""
    f = r["vegetation"]["forest"]
    vm = r["vegetation"]["material"]
    variants = [pine.silhouette({**vm, **f["pine"], "height": f["nominal_height"], "width": float(g.uniform(*f["width_range"]))},
                                np.random.default_rng(g.integers(1, 2**63))) for _ in range(f["variants"])]
    x, y, vig, st = scatter.area(g, frame, f["y_range"], f["spacing"], f["spacing_growth"], f["density_scale"],
                                 f["threshold"], f.get("clearing_scale"), f.get("clearing_threshold", 0.0))
    z = hill_z(x, y)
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
    me = util.mesh_data("forest", V, F, C)
    me.materials.append(material)
    util.obj("forest", me, col, "vegetation.forest", "tree_far")
    st.update(trees=int(len(x)), triangles=int(len(F)))
    return st


def _style_setup(scene, st, sun):
    """EEVEE study: switch engine, light the scene with the art light, add a planar probe so the lake reflects."""
    if st["mode"] != "eevee":
        return {"mode": st["mode"]}
    from blender import runtime
    runtime.eevee(scene, st.get("eevee", {}))
    lamp = bpy.data.objects["sun"]
    lamp.rotation_euler = util.look_dir_euler([-v for v in style.art_vector(st["light"])])
    lamp.data.use_shadow = True
    if not st.get("eevee", {}).get("planar_probe", False):
        return {"mode": "eevee"}
    pr = bpy.data.lightprobes.new("lake_probe", "PLANE")
    o = bpy.data.objects.new("lake_probe", pr)
    o.location = (0, 3000, 0.0)
    o.scale = (20000, 20000, 1)
    o["studio_component"] = "landscape.water"
    scene.collection.objects.link(o)
    return {"mode": "eevee"}


def _canopy(c, g, frame, hill_z, material, col):
    """Distant forest as canopy stands: fewer, larger shapes sized in target pixels, in clumps with clearings."""
    x, y, vig, stats = scatter.area(g, frame, c["y_range"], c["spacing"], c["spacing_growth"], c["density_scale"],
                                    c["threshold"], c.get("clearing_scale"), c.get("clearing_threshold", 0.0))
    z = hill_z(x, y)
    ok = z > c.get("min_ground", 2.0)
    x, y, z, vig = x[ok], y[ok], z[ok], vig[ok]
    mpp = frame.k * y / c.get("ref_width_px", 320)     # metres per target pixel at each stand's depth
    mpp = mpp * (0.75 + 0.35 * vig)                     # bigger stands inside the clumps
    V, F, C = canopy.build_stands(c["stand"], g, x, y, z - 0.3 * mpp, mpp, util.srgb(c["stand"].get("foliage", "#43774a")))
    me = util.mesh_data("canopy", V, F, C)
    me.materials.append(material)
    util.obj("canopy", me, col, "vegetation.forest", "tree_far")
    stats.update(stands=int(len(x)), triangles=int(len(F)))
    return stats
