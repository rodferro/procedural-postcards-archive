"""Animation frames (Phase 3, Part B): the scene is built once, then each scheduled frame sets the animated inputs
(util.anim_value nodes) and renders one supersampled render with the finishing passes.

The schedule (`schedule.json` in the build folder, written by lib/animate.py) lists frames as
{"index": i, "values": {key: offset from the frame-0 value}}; values are a pure function of the frame index, so any frame can be rendered
alone. Each frame is written as passes/f<index>.npz with the same arrays as a passes build. The scene signature,
with every animated input back at its frame-0 value, must not change across the frames."""
import json, time
import bpy
import numpy as np
from . import passes, runtime, signature, util, noise


def run(scene, recipe, scene_dir, out):
    import importlib.util
    sched = json.loads((out / "schedule.json").read_text())
    p = dict(passes.DEFAULTS); p.update(recipe.get("passes", {}))
    util.AOVS, util.ANIM = True, {}
    spec = importlib.util.spec_from_file_location("scene_module", scene_dir / "scene.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    t = time.perf_counter()
    info = mod.build(scene, recipe)
    timings = {"construct": round(time.perf_counter() - t, 2), "frames": {}}
    if p["emission_sampling"]:
        for m in passes._authored_materials(scene):
            m.cycles.emission_sampling = p["emission_sampling"]
    vl = scene.view_layers[0]
    vl.use_pass_object_index = True
    vl.use_pass_z = True
    for name in passes.AOV_NAMES:
        aov = vl.aovs.add(); aov.name = name; aov.type = "VALUE"
    if scene.render.engine != "CYCLES":   # Eevee has no object-index pass: every material writes its object's index
        aov = vl.aovs.add(); aov.name = "role"; aov.type = "VALUE"
        for m in bpy.data.materials:
            if m.node_tree:
                oi = m.node_tree.nodes.new("ShaderNodeObjectInfo")
                ao = m.node_tree.nodes.new("ShaderNodeOutputAOV"); ao.aov_name = "role"
                m.node_tree.links.new(oi.outputs["Object Index"], ao.inputs["Value"])
    s = scene.render.image_settings
    s.media_type = "MULTI_LAYER_IMAGE"; s.file_format = "OPEN_EXR_MULTILAYER"; s.color_depth = "32"
    bpy.context.view_layer.update()
    before = signature.components(scene)
    missing = sorted({k for f in sched["frames"] for k in f["values"]} - set(util.ANIM))
    if missing:
        raise RuntimeError(f"schedule animates inputs the scene does not have: {missing}")
    (out / "passes").mkdir(exist_ok=True)
    size, samples = sched["size"], sched["samples"]
    for f in sched["frames"]:
        for k, v in f["values"].items():   # offsets from frame 0: 0.0 leaves the frame-0 value exactly
            tree, node, base = util.ANIM[k]
            tree.nodes[node].outputs[0].default_value = base + v
        exr = out / f"passes/f{f['index']:05d}.exr"
        timings["frames"][f["index"]] = runtime.render(scene, exr, tuple(size), samples)
        np.savez_compressed(out / f"passes/f{f['index']:05d}.npz", **passes._read(exr))
        exr.unlink()   # the .npz holds everything finishing and the metrics read
    for k, (tree, node, base) in util.ANIM.items():
        tree.nodes[node].outputs[0].default_value = base
    after = signature.components(scene)
    if before != after:
        raise RuntimeError("scene changed across frames beyond its animated inputs")
    return {"timings_s": timings, "scene": info, "components": before, "animated": sorted(util.ANIM),
            "frame0": {k: b for k, (_, _, b) in util.ANIM.items()}, "warnings": list(noise.WARNINGS)}
