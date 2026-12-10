"""Blender-side entry point: blender --background --factory-startup --python blender/run.py -- <args>.

Modes: `preview` builds the scene from a resolved recipe, saves scene.blend and renders preview stills;
`pines` renders the pine variation sheets. Writes reports/blender-<mode>.json (timings, seeds, signatures)."""
import argparse, importlib.util, json, sys, time
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
import bpy  # noqa: E402
from blender import runtime, signature  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--mode", required=True)
ap.add_argument("--recipe", type=Path, required=True)
ap.add_argument("--scene-dir", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
recipe = json.loads(a.recipe.read_text())
report = {"blender": {"version": bpy.app.version_string, "build_hash": bpy.app.build_hash.decode()}, "timings_s": {}}
from lib import roles  # noqa: E402
roles.ROLES.update(roles.table(recipe.get("roles")))   # a scene's extra roles, before any object is tagged
report["roles"] = dict(roles.ROLES)
scene = runtime.reset(a.out)
runtime.configure(scene, recipe["render"])

if a.mode == "preview":
    spec = importlib.util.spec_from_file_location("scene_module", a.scene_dir / "scene.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    t = time.perf_counter()
    info = mod.build(scene, recipe)
    report["timings_s"]["construct"] = round(time.perf_counter() - t, 2)
    report["scene"] = info
    bpy.context.view_layer.update()   # evaluated world matrices (before 1B, rotations were missing from placement hashes)
    report["components"] = signature.components(scene)
    t = time.perf_counter()
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out / "scene.blend"), check_existing=False, compress=True)
    report["timings_s"]["save_blend"] = round(time.perf_counter() - t, 2)
    (a.out / "raw").mkdir(exist_ok=True)
    for w, h in recipe["render"]["preview_sizes"]:
        report["timings_s"][f"render_{w}x{h}"] = runtime.render(scene, a.out / f"raw/preview-{w}x{h}.png", (w, h))
elif a.mode == "passes":
    from blender import passes
    report.update(passes.run(scene, recipe, a.scene_dir, a.out))
elif a.mode == "anim":
    from blender import anim
    report.update(anim.run(scene, recipe, a.scene_dir, a.out))
elif a.mode == "pines":
    from blender import pine_sheet
    report.update(pine_sheet.run(scene, recipe, a.out))
from blender import noise  # noqa: E402
report["warnings"] = list(noise.WARNINGS)   # e.g. legacy noise thresholds that disable an effect
(a.out / "reports").mkdir(exist_ok=True)
(a.out / f"reports/blender-{a.mode}.json").write_text(json.dumps(report, indent=2) + "\n")
print("STUDIO_DONE", a.mode, json.dumps(report["timings_s"]), flush=True)
