"""Alpine meadow composition (Phase 2): turns recipe.json into a Blender scene using the Studio library.

Composition only: where the massif, the hills and the path go, which pines stand where. Every surface comes from a
library generator and a look in blender/environment/looks.py."""
import numpy as np
from lib.streams import resolve
from blender import util
from blender.landscape import terrain, bank, path
from blender.environment import sky, clouds, style, looks, atmosphere
from blender.assets import wildflowers
from blender.placement.frame import Frame

STREAMS = ["terrain.far_range", "terrain.hills", "terrain.meadow", "landscape.bank", "landscape.path",
           "environment.clouds", "vegetation.scattered", "vegetation.placed", "vegetation.framing", "vegetation.forest", "assets.wildflowers"]


def build(scene, r):
    seeds = {s: resolve(r, s) for s in STREAMS}
    rng = {s: np.random.default_rng(v) for s, v in seeds.items()}
    frame = Frame(r["camera"])
    from blender import runtime
    runtime.camera(scene, r["camera"], frame)
    env, land, veg = util.collection("environment"), util.collection("landscape"), util.collection("vegetation")
    info = {"seeds": seeds, "stats": {}}
    stats = info["stats"]

    info["sun"] = sky.build(r["sky"], env, "environment.sky")
    sv = info["sun"]["sun_vector"]
    info["sun_screen"] = [round(0.5 + (sv[0] / sv[1]) / frame.k, 5), round(frame.h0 + (sv[2] / sv[1]) / frame.kh, 5)]
    clouds.build(r["clouds"], frame, rng["environment.clouds"], env, "environment.clouds")
    st = r["style"]
    style.check_mode(st["mode"])
    haze = {**r["atmosphere"], **st.get("atmosphere", {})}
    if haze.get("sun_glow"):
        haze["sun_glow"] = {**haze["sun_glow"], "sun_vector": sv}
    sw = {**st["sun_warm"], "sun_vector": sv}
    warm = lambda key: (sw, sw["amounts"][key]) if sw["amounts"].get(key) else None
    T = r["terrain"]

    # the massif, the forested hills, and the meadow climbing toward them
    m, shade = looks.mountain_material("far_range", T["far_range_look"], st, st["far_range"], haze, warm("far_range"))
    _, _, stats["far_range"] = terrain.build({**T["far_range"], "shade": shade}, rng["terrain.far_range"], "far_range",
                                             land, "terrain.far_range", "mountain", m)
    m, shade = looks.patch_material("hills", T["hills_look"], st, st["hills"], haze, warm("hills"))
    _, hill_z, stats["hills"] = terrain.build({**T["hills"], "shade": shade}, rng["terrain.hills"], "hills", land,
                                              "terrain.hills", "hill", m)
    m, shade = looks.patch_material("meadow", T["meadow_look"], st, st["meadow"], haze, warm("meadow"))
    meadow, meadow_z, stats["meadow"] = terrain.build({**T["meadow"], "shade": shade}, rng["terrain.meadow"], "meadow",
                                                      land, "terrain.meadow", "hill", m)

    # foreground ground with grass and stones (the bank generator, with no water behind it)
    b = r["bank"]
    gm, grm, stm = looks.ground_materials(b, st, warm("grass"), warm("stones"))
    ground, grass, stats["bank"] = bank.build({k: v for k, v in b.items() if k not in ("soil", "grass", "moss")},
                                              rng["landscape.bank"], land, "landscape.bank", gm, grm, stm)

    # the path, laid over both grounds; grass and stones standing on it are cleared
    pp = dict(r["path"])
    pp["points"] = [[frame.x(sx, D), D] for sx, D in pp.pop("screen_points")]
    pm_ = looks.pine_material("path", st, st["path"], haze, warm("path"))   # a foliage-style material: tones by light and vertex colour
    stones = [o for o in land.objects if o.get("studio_role") == "rock"]   # the bank's, before the path adds its own
    _, on_path, stats["path"] = path.build(pp, rng["landscape.path"], land, "landscape.path", pm_, [ground, meadow], stm)
    edges = r.get("path_edges", {})   # a negative margin leaves grass over the path's edges, so they fray
    stats["path"].update(path.carve([grass] + stones, on_path, edges.get("carve_margin", 0.05)))

    # wildflower drifts over both grounds, off the path
    fl, n, shader, out = wildflowers.material()
    atmosphere.apply(n, shader, out, haze)
    _, stats["wildflowers"] = wildflowers.build(r["wildflowers"], rng["assets.wildflowers"], frame,
                                                path.ground_sampler([ground, meadow]), land, "assets.wildflowers", fl,
                                                exclude=lambda x, y: on_path(x, y, edges.get("flower_margin", 0.1)))

    # forest on the hills (none on the low meadow floor: `min_ground`)
    fm = looks.pine_material("canopy", st, st["canopy"]["material"], haze, warm("forest"))
    stats["canopy"] = looks.canopy_forest(st["canopy"], rng["vegetation.forest"], frame, hill_z, fm, veg)

    # scattered pines on the meadow: groups and singles, kept off the path
    pm = looks.pine_material("pine", st, st["scattered"], haze, warm("scattered"))
    vm = r["vegetation"]["material"]
    g = rng["vegetation.scattered"]
    for grp in r["vegetation"]["scattered"]:
        n = looks.pine_rows(grp, vm, g, pm, meadow_z, veg, "vegetation.scattered", stats, name=f"pine_{grp['name']}")
        stats[f"scattered_{grp['name']}"] = n
    off = [o for o in veg.objects if o.get("studio_component") == "vegetation.scattered"
           and on_path(o.location.x, o.location.y, r["vegetation"]["path_clearance"])[0]]
    for o in off:
        veg.objects.unlink(o)
    stats["scattered_off_path"] = len(off)
    # a few pines placed by hand in screen terms, standing on the meadow
    for i, f in enumerate(r["vegetation"].get("placed", [])):
        base = float(meadow_z(frame.x(f["screen_x"], f["distance"]), f["distance"])) - 0.3
        looks.screen_pines([f], vm, rng["vegetation.placed"], frame, base, pm, veg, "vegetation.placed", stats,
                           name=f"pine_placed_{i}", role="tree_far", key=f"placed_{i}")

    # near pines, placed and sized in screen terms
    near = looks.pine_material("pine_near", st, st["framing"], haze)
    looks.screen_pines(r["vegetation"]["framing"], vm, rng["vegetation.framing"], frame, b["top_z"] - 0.3, near, veg,
                       "vegetation.framing", stats)
    return info
