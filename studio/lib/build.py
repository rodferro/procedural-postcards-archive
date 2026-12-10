"""Host orchestration for Blender stages: resolve the recipe, run Blender headless into a new build folder, record a
manifest, and assemble review images."""
import copy, json, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from . import infra


def load_recipe(scene, sets, path=None):
    sdir = infra.STUDIO / "scenes" / scene
    recipe = json.loads(((Path(path).resolve()) if path else sdir / "recipe.json").read_text())
    applied = []
    for item in sets:
        path, _, value = item.partition("=")
        node = recipe
        keys = path.split(".")
        for k in keys[:-1]:
            node = node[int(k)] if isinstance(node, list) else node[k]
        last = keys[-1]
        val = json.loads(value)
        if isinstance(node, list):
            node[int(last)] = val
        else:
            node[last] = val
        applied.append({path: val})
    return sdir, recipe, applied


def run(a):
    sdir, recipe, applied = load_recipe(a.scene, a.set, a.recipe)
    blender = infra.discover_blender(a.blender)
    bv = infra.blender_version(blender, a.allow_blender_mismatch)
    out = infra.new_build(a.scene, a.build_id and f"{a.cmd}-{a.build_id}" or None)
    resolved = copy.deepcopy(recipe)
    resolved["recipe_overrides"] = applied
    infra.write_json(out / "resolved-recipe.json", resolved)
    manifest = {"schema": 1, "scene": a.scene, "mode": a.cmd, "status": "running", "started_utc": infra.utc_now(),
                "recipe_file": str(a.recipe or "recipe.json"),
                "recipe_sha256": infra.sha256(a.recipe or sdir / "recipe.json"), "recipe_overrides": applied,
                "seed_scene": recipe["seeds"]["scene"], "blender": bv, "host": infra.host_tools(),
                "git": infra.git_state(), "sources": infra.source_hashes(), "timings_s": {}}
    infra.write_json(out / "manifest.json", manifest)
    t = time.perf_counter()
    try:
        cmd = infra.run_blender(blender, infra.STUDIO / "blender/run.py",
                                ["--mode", a.cmd, "--recipe", out / "resolved-recipe.json", "--scene-dir", sdir,
                                 "--out", out], out, f"blender-{a.cmd}.log")
        manifest["blender_command"] = cmd
        manifest["timings_s"]["blender_process"] = round(time.perf_counter() - t, 2)
        rep = json.loads((out / f"reports/blender-{a.cmd}.json").read_text())
        manifest["timings_s"].update(rep["timings_s"])
        if a.cmd in ("preview", "passes"):
            manifest["stream_seeds"] = rep["scene"]["seeds"]
            manifest["components"] = rep["components"]
            if "sun_screen" in rep["scene"]:
                manifest["sun_screen"] = rep["scene"]["sun_screen"]
        if a.cmd == "preview":
            preview_sheet(out, sdir, recipe)
        elif a.cmd == "passes":
            manifest["renders"] = rep["renders"]
            manifest["roles"] = rep["roles"]   # this build's role numbers, read by finishing
        else:
            pine_sheets(out, rep)
        manifest["status"] = "review_required"
    except BaseException as e:
        manifest["status"] = "failed"
        manifest["error"] = str(e)
        raise
    finally:
        manifest["finished_utc"] = infra.utc_now()
        manifest["artifacts"] = {str(p.relative_to(out)): {"sha256": infra.sha256(p), "bytes": p.stat().st_size}
                                 for p in sorted(out.rglob("*")) if p.is_file() and "runtime" not in p.relative_to(out).parts
                                 and p.name != "manifest.json"}
        infra.write_json(out / "manifest.json", manifest)
    print(json.dumps({"status": manifest["status"], "build": str(out), "timings_s": manifest["timings_s"]}, indent=2))
    return out


def font(size):
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        if Path(f).is_file():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def labelled(panels, cols, title, path, bg="#101820"):
    """panels: [(image, label)], all already at display size."""
    w, h = panels[0][0].size
    m, top, lab = 24, 64, 34
    rows = (len(panels) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * m, top + rows * (h + lab + m)), bg)
    d = ImageDraw.Draw(sheet)
    d.text((m, 18), title, font=font(26), fill="#f0ead6")
    for i, (im, label) in enumerate(panels):
        x = m + (i % cols) * (w + m); y = top + (i // cols) * (h + lab + m)
        sheet.paste(im, (x, y))
        d.text((x, y + h + 6), label, font=font(18), fill="#a9c2c9")
    sheet.save(path)


def preview_sheet(out, sdir, recipe):
    (out / "reviews").mkdir(exist_ok=True)
    D = (1280, 720)
    panels = []
    if (sdir / "reference/webgl-320x180.png").exists():   # scenes without a WebGL original have no reference
        ref = Image.open(sdir / "reference/webgl-320x180.png").convert("RGB")
        panels.append((ref.resize(D, Image.NEAREST), "WebGL reference 320x180 (nearest x4)"))
    for w, h in recipe["render"]["preview_sizes"]:
        im = Image.open(out / f"raw/preview-{w}x{h}.png").convert("RGB")
        panels.append((im.resize(D, Image.NEAREST), f"Blender raw {w}x{h} (nearest x{1280 // w}), no finishing"))
    labelled(panels, 2, f"{recipe.get('title', sdir.name)}: preview", out / "reviews/preview-sheet.png")


def pine_sheets(out, rep):
    (out / "reviews").mkdir(exist_ok=True)
    files = rep["files"]
    big = Image.open(out / files["96px-scene-light"]).convert("RGB")
    W, BH = big.width * 2, big.height * 2
    panels = []
    for key in ("96px-side-light", "96px-scene-light", "40px-scene-light", "16px-scene-light", "8px-scene-light"):
        im = Image.open(out / files[key]).convert("RGB")
        k = max(1, min(W // im.width, BH // im.height))
        canvas = Image.new("RGB", (W, BH), "#101820")
        canvas.paste(im.resize((im.width * k, im.height * k), Image.NEAREST), (0, 0))
        panels.append((canvas,
                       f"{key.replace('-', ' ')} (tree height {key.split('px')[0]} px, nearest x{k})"))
    labelled(panels[:2], 1, "Pine generator: structure (side light) and scene back light, 96 px trees",
             out / "reviews/pines-structure.png")
    labelled(panels[1:], 2, "Pine generator at projected sizes: 96 / 40 px (framing) to 16 / 8 px (shoreline)",
             out / "reviews/pines-sizes.png")
    rows = "\n".join(f"row {i + 1}: {l}" for i, l in enumerate(rep["row_labels"]))
    (out / "reviews/pines-rows.txt").write_text(rows + "\n")
