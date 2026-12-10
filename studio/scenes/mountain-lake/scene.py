"""Mountain lake composition: turns recipe.json into a Blender scene using the Studio generators.

This file is the only place that knows about this picture: where the peak goes, how far the shore is, which pines
frame it. Generators get parameters and their own random stream; nothing here draws geometry itself."""
import numpy as np
import bpy
from lib.streams import resolve
from blender import util
from blender.landscape import terrain, bank, water
from blender.environment import sky, clouds, style, looks
from blender.placement.frame import Frame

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
    sv = info["sun"]["sun_vector"]
    # where the sun sits on screen (0..1 from the bottom-left): finishing aims screen-space effects with it
    info["sun_screen"] = [round(0.5 + (sv[0] / sv[1]) / frame.k, 5), round(frame.h0 + (sv[2] / sv[1]) / frame.kh, 5)]
    clouds.build(r["clouds"], frame, rng["environment.clouds"], env, "environment.clouds")
    wp = r["water"]
    if wp.get("glitter"):
        wp = {**wp, "glitter": {**wp["glitter"], "sun_vector": sv}}
    water.build(wp, rng["landscape.water"], land, "landscape.water")
    haze = r["atmosphere"]
    st = r.get("style")    # 1A.2 stylised shading study; without it the scene is built exactly as in 1A.1
    warm = lambda key: None
    if st:
        style.check_mode(st["mode"])
        haze = {**haze, **st.get("atmosphere", {})}
        if haze.get("sun_glow"):
            haze["sun_glow"] = {**haze["sun_glow"], "sun_vector": sv}
        if st.get("sun_warm"):   # 1D: lit tones warm up near the sun, per surface
            sw = {**st["sun_warm"], "sun_vector": sv}
            warm = lambda key: (sw, sw["amounts"][key]) if sw["amounts"].get(key) else None

    # far range: rock and snow by altitude and slope, patchy two-tone rock, aerial perspective
    m, shade = looks.mountain_material("far_range", r["terrain"]["far_range_look"], st, st and st["far_range"], haze,
                                       warm("far_range"))
    far_params = r["terrain"]["far_range"] if shade is None else {**r["terrain"]["far_range"], "shade": shade}
    _, _, stats = terrain.build(far_params, rng["terrain.far_range"], "far_range", land,
                                "terrain.far_range", "mountain", m)
    info["stats"]["far_range"] = stats

    # hills: forest-covered, in two-tone patches (the reference's banded fbm), hazed with distance
    m, shade = looks.patch_material("hills", r["terrain"]["hills_look"], st, st and st["hills"], haze, warm("hills"))
    hill_params = r["terrain"]["hills"] if shade is None else {**r["terrain"]["hills"], "shade": shade}
    _, hill_z, stats = terrain.build(hill_params, rng["terrain.hills"], "hills", land, "terrain.hills", "hill", m)
    info["stats"]["hills"] = stats

    # near bank and grass
    b = r["bank"]
    gm, grm, stm = looks.ground_materials(b, st, warm("grass"), warm("stones"))
    bank_params = {k: v for k, v in b.items() if k not in ("soil", "grass", "moss")}
    _, grass_obj, stats = bank.build(bank_params, rng["landscape.bank"], land, "landscape.bank", gm, grm, stm)
    info["stats"]["bank"] = stats

    # one pine material for every tree; haze comes from distance, so near and far trees share it
    pm = looks.pine_material("pine", st, st and st["shoreline"], haze, warm("shoreline"))
    vm = r["vegetation"]["material"]

    # shoreline: rows of small low-detail pines, instanced from a pool of variants
    info["stats"]["shoreline_trees"] = looks.pine_rows(r["vegetation"]["shoreline"], vm, rng["vegetation.shoreline"], pm,
                                                       hill_z, veg, "vegetation.shoreline", info["stats"])

    if st and st.get("canopy"):   # distant forest as canopy stands instead of individual trees
        fm = looks.pine_material("canopy", st, st["canopy"]["material"], haze, warm("forest"))
        info["stats"]["canopy"] = looks.canopy_forest(st["canopy"], rng["vegetation.forest"], frame, hill_z, fm, veg)
    elif r["vegetation"].get("forest"):
        # thousands of tiny trees: plain and cheap without a style
        fm = looks.pine_material("forest", st, st and st["forest"], haze, warm("forest"), translucency=0.0)
        info["stats"]["forest"] = looks.silhouette_forest(r["vegetation"]["forest"], vm, rng["vegetation.forest"],
                                                          frame, hill_z, fm, veg)

    # framing pines on the near bank, placed and sized in screen terms
    near_mat = pm
    if st:
        rim = st.get("rim") and dict(st["rim"], sun_vector=info["sun"]["sun_vector"])
        near_mat = looks.pine_material("pine_near", st, st["framing"], haze, rim=rim)
    elif r.get("rim"):   # near trees get their own material with the stylised rim on the sun's side
        near_mat = looks.pine_material("pine_near", None, None, haze, translucency=r["rim"].get("translucency", 0.18),
                                       rim=dict(r["rim"], sun_vector=info["sun"]["sun_vector"]))
    looks.screen_pines(r["vegetation"]["framing"], vm, rng["vegetation.framing"], frame, b["top_z"] - 0.3, near_mat,
                       veg, "vegetation.framing", info["stats"])
    return info
