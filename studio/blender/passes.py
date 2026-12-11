"""Render passes for the finishing stage (1B): one scene build, rendered at every target and supersampled size.

Each render is a multilayer EXR (kept for inspection) plus an .npz the host-side finishing reads without an EXR
library: `combined` (scene-linear Rec.709, float32), `role` (semantic role from the object-index pass, uint8),
`accent` (rim-highlight AOV, 0..1), `streak` (water light-streak AOV, 0..1), `glint`
(sun glitter AOV, 0..1, 1D), `depth` (metres). The scene's component signature is taken before and
after rendering and must not change: every size sees the same geometry, materials and placement."""
import importlib.util, json, time
import numpy as np
import bpy
from . import runtime, signature
from . import util, noise

DEFAULTS = {"renders": [{"name": "native-320", "size": [320, 180]}, {"name": "native-640", "size": [640, 360]},
                        {"name": "ss-1280", "size": [1280, 720], "samples": 16}],
            "emission_sampling": None}


def run(scene, recipe, scene_dir, out):
    p = dict(DEFAULTS); p.update(recipe.get("passes", {}))
    util.AOVS = True
    spec = importlib.util.spec_from_file_location("scene_module", scene_dir / "scene.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    t = time.perf_counter()
    info = mod.build(scene, recipe)
    timings = {"construct": round(time.perf_counter() - t, 2)}
    if p["emission_sampling"]:   # emissive land as light sources: measured as noise only, so skip sampling it
        for m in _authored_materials(scene):
            m.cycles.emission_sampling = p["emission_sampling"]
    vl = scene.view_layers[0]
    vl.use_pass_object_index = True
    vl.use_pass_z = True
    for name in AOV_NAMES:
        aov = vl.aovs.add(); aov.name = name; aov.type = "VALUE"
    s = scene.render.image_settings
    s.media_type = "MULTI_LAYER_IMAGE"; s.file_format = "OPEN_EXR_MULTILAYER"; s.color_depth = "32"
    bpy.context.view_layer.update()      # evaluate world matrices first, so the signature reflects what renders
    before = signature.components(scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"), check_existing=False, compress=True)
    (out / "passes").mkdir(exist_ok=True)
    files = {}
    for r in p["renders"]:
        exr = out / f"passes/{r['name']}.exr"
        timings[f"render_{r['name']}"] = runtime.render(scene, exr, tuple(r["size"]), r.get("samples"))
        np.savez_compressed(out / f"passes/{r['name']}.npz", **_read(exr))
        files[r["name"]] = {"size": r["size"], "samples": r.get("samples", scene.cycles.samples)}
        scene.cycles.samples = recipe["render"]["samples"]
    after = signature.components(scene)
    if before != after:
        diff = {k: (before.get(k), after.get(k)) for k in set(before) | set(after) if before.get(k) != after.get(k)}
        raise RuntimeError(f"scene changed between renders: {json.dumps(diff)[:2000]}")
    return {"timings_s": timings, "scene": info, "components": before, "renders": files,
            "emission_sampling": p["emission_sampling"], "warnings": list(noise.WARNINGS)}


AOV_NAMES = ("accent", "streak", "glint")   # rim highlight, water streak and sun glitter masks (custom passes)
LIT_ROLES = {"sky", "cloud", "water"}   # emissive by design (sky, cloud cards) or physically shaded (water)


def _authored_materials(scene):
    """Materials with authored emissive shading: those on objects of a landscape or vegetation role."""
    mats = {}
    for o in scene.objects:
        if o.get("studio_role") and o["studio_role"] not in LIT_ROLES and o.type == "MESH":
            for m in o.data.materials:
                if m and any(nd.bl_idname == "ShaderNodeEmission" for nd in m.node_tree.nodes):
                    mats[m.name] = m
    return [mats[k] for k in sorted(mats)]


def _read(path):
    import OpenImageIO as oiio
    inp = oiio.ImageInput.open(str(path))
    parts, i = {}, 0
    while inp.seek_subimage(i, 0):
        sp = inp.spec()
        a = np.asarray(inp.read_image(i, 0, 0, sp.nchannels, oiio.FLOAT)).reshape(sp.height, sp.width, sp.nchannels)
        parts[sp.channelnames[0].split(".")[1]] = a
        i += 1
    inp.close()
    return {"combined": parts["Combined"][..., :3].astype(np.float32),
            "role": np.rint(parts["Object Index" if "Object Index" in parts else "role"][..., 0]).astype(np.uint8),
            "accent": parts["accent"][..., 0].astype(np.float32),
            "streak": parts["streak"][..., 0].astype(np.float32),
            "glint": parts["glint"][..., 0].astype(np.float32),
            "depth": parts["Depth"][..., 0].astype(np.float32)}
