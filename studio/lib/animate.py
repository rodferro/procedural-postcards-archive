"""Animation test (Phase 3, Part B): render a short clip of a scene, finish every frame, measure its stability.

    studio.py anim --scene mountain-lake --build-id ID [--seconds 4] [--frames 0 60]   render frames (Blender)
    studio.py anim-finish --scene mountain-lake --anim ID --tag NAME [--lock frame0]   finish frames, run metrics

Motion is driven by the scene's animation.json:
- **The frame index is the only input.** Frame i is at t = i / fps. Every animated input's offset from its frame-0
  value is a pure function of t and the world seed, so any frame renders alone.
- **"drift" inputs** move by rate × D(t), where D is the integral of a seeded wind curve (mean 1, so D(t) ≈ t),
  precomputed at 10 Hz and interpolated. Speeds swing with the wind but never reverse, as in the WebGL app; never
  time × speed.
- **"step" inputs** jump by `jump` every 1/hz seconds (the glitter's own rate).
Offsets are 0 at frame 0, so frame 0 is the approved still.

Rendering: one supersampled render per frame (the finishing source for 640 and 320), chunks of frames per Blender
run. Each frame's float passes are compacted on the host to what finishing and the metrics read: the display image
(the same conversion as finish.load), the role, the accent mask (accent or glint > 0.5, which is all the
supersampled reduction uses) and the glint mask."""
import json, time
from argparse import Namespace
import numpy as np
from . import build, finish, infra
from .streams import stream_seed

TABLE_HZ = 10
MOTION_KEYS = ("fps", "render", "wind", "inputs", "snap_width", "snap_inputs")   # what a build's frames depend on (not review settings)


def config(scene):
    return json.loads((infra.STUDIO / f"scenes/{scene}/animation.json").read_text())


def drift_table(cfg, seed, seconds):
    """D(t) at TABLE_HZ: the running integral of the wind, w(t) = mean * (1 + swing * (2 * noise - 1))."""
    from blender import noise as vn
    w = cfg["wind"]
    t = np.arange(int(seconds * TABLE_HZ) + 2) / TABLE_HZ
    wind = w["mean"] * (1 + w["swing"] * (2 * vn.value1(t / w["period_s"], stream_seed(seed, "animation.wind") % 100000) - 1))
    D = np.concatenate([[0.0], np.cumsum((wind[1:] + wind[:-1]) / 2 / TABLE_HZ)])
    return t, D


def offsets(cfg, seed, i, table=None):
    """The animated inputs' offsets from frame 0 at frame index i: {key: offset}."""
    t_i = i / cfg["fps"]
    tt, D = table if table is not None else drift_table(cfg, seed, t_i + 1)
    d = float(np.interp(t_i, tt, D))
    out = {}
    snap_h = cfg["snap_width"] * 9 / 16 if cfg.get("snap_width") else None   # output rows per screen height
    for k, s in cfg["inputs"].items():
        if s["mode"] == "drift":
            out[k] = s["rate"] * d
            if snap_h and k in cfg.get("snap_inputs", []):   # whole output pixels at snap_width (screen-height units)
                out[k] = float(np.round(out[k] * snap_h) / snap_h)
        elif s["mode"] == "step":
            out[k] = s["jump"] * np.floor(t_i * s["hz"] + 1e-9)
        elif s["mode"] == "fixed":
            out[k] = 0.0
    return out


def run(a):
    """Render frames into builds/<scene>/anim-<id>/passes (compacted .npz per frame), in chunks."""
    cfg = config(a.scene)
    for item in getattr(a, "anim_set", None) or []:   # render-side variants, e.g. render.samples=4
        k, _, v = item.partition("=")
        node = cfg
        for x in k.split(".")[:-1]:
            node = node[x]
        node[k.split(".")[-1]] = json.loads(v)
    sdir, recipe, applied = build.load_recipe(a.scene, getattr(a, "set", None) or [], None)
    seed = recipe["seeds"]["scene"]
    n = int(round(a.seconds * cfg["fps"]))
    frames = list(range(a.frames[0], a.frames[1])) if a.frames else list(range(n))
    out = infra.BUILDS / a.scene / f"anim-{a.build_id}"
    new = not out.exists()
    if new:
        out = infra.new_build(a.scene, f"anim-{a.build_id}")
        recipe["recipe_overrides"] = applied
        infra.write_json(out / "resolved-recipe.json", recipe)
        infra.write_json(out / "animation.json", cfg)
    elif json.loads((out / "resolved-recipe.json").read_text()).get("recipe_overrides", []) != applied:
        raise SystemExit(f"{out.name} was rendered with different recipe overrides")
    blender = infra.discover_blender(a.blender)
    bv = infra.blender_version(blender, a.allow_blender_mismatch)
    table = drift_table(cfg, seed, max(frames) / cfg["fps"] + 1)
    mpath = out / "manifest.json"
    man = json.loads(mpath.read_text()) if mpath.exists() else {
        "schema": 1, "scene": a.scene, "mode": "anim", "started_utc": infra.utc_now(), "seed_scene": seed,
        "recipe_sha256": infra.sha256(sdir / "recipe.json"), "animation_sha256": infra.sha256(sdir / "animation.json"),
        "blender": bv, "host": infra.host_tools(), "git": infra.git_state(), "sources": infra.source_hashes(),
        "fps": cfg["fps"], "frames": {}, "timings_s": {"blender_runs": []}}
    motion_keys = lambda c: {k: c.get(k) for k in MOTION_KEYS}
    if motion_keys(json.loads((out / "animation.json").read_text())) != motion_keys(cfg):
        raise SystemExit(f"{out.name} was rendered with different motion settings in animation.json")
    todo = [i for i in frames if str(i) not in man["frames"] or a.rerender]
    sub = a.subdir or "passes"
    for c0 in range(0, len(todo), cfg["chunk"]):
        chunk = todo[c0:c0 + cfg["chunk"]]
        sched = {"size": cfg["render"]["size"], "samples": cfg["render"]["samples"],
                 "frames": [{"index": i, "values": offsets(cfg, seed, i, table)} for i in chunk]}
        infra.write_json(out / "schedule.json", sched)
        t = time.perf_counter()
        infra.run_blender(blender, infra.STUDIO / "blender/run.py",
                          ["--mode", "anim", "--recipe", out / "resolved-recipe.json", "--scene-dir", sdir, "--out", out],
                          out, f"blender-anim-{chunk[0]:05d}.log")
        wall = round(time.perf_counter() - t, 2)
        rep = json.loads((out / "reports/blender-anim.json").read_text())
        man["sun_screen"] = rep["scene"].get("sun_screen")
        man["roles"] = rep["roles"]
        man["animated"] = rep["animated"]
        man["timings_s"]["blender_runs"].append({"first": chunk[0], "frames": len(chunk), "wall": wall,
                                                 "construct": rep["timings_s"]["construct"]})
        for i in chunk:
            raw = out / f"passes/f{i:05d}.npz"
            img, role, acc = finish.load(out / "passes", f"f{i:05d}")
            with np.load(raw) as d:
                glint = d["glint"] > 0.5
                depth = d["depth"]
            # cloud layer per pixel (nearest layer distance; 255 elsewhere), so finishing can move each layer's
            # edge roughening with it
            dist = np.array([c["distance"] for c in recipe["clouds"]])
            layer = np.where(role == finish.ROLES["cloud"], np.abs(depth[..., None] - dist).argmin(-1), 255).astype(np.uint8)
            dest = out / sub / f"f{i:05d}.npz"
            dest.parent.mkdir(exist_ok=True)
            np.savez_compressed(dest, img=img, role=role, acc=(acc > 0.5).astype(np.uint8), glint=glint.astype(np.uint8), layer=layer)
            if dest != raw:
                raw.unlink()
            import hashlib
            man["frames"][str(i)] = {"render_s": rep["timings_s"]["frames"][str(i)], "offsets": sched["frames"][chunk.index(i)]["values"],
                                     "pixels_sha256": hashlib.sha256(img.tobytes() + role.tobytes()).hexdigest()}
        infra.write_json(mpath, man)
    print(out)
    return out


def load_frame(d, i, sub="passes"):
    z = np.load(d / sub / f"f{i:05d}.npz")
    return z["img"], z["role"], z["acc"].astype(np.float32), z["glint"], (z["layer"] if "layer" in z.files else None)


def warp_shift(layer, offs, cfg, res, amp):
    """Per output pixel, the whole-pixel x shift of the cloud layer it shows (0 elsewhere), widened by the warp's
    reach so the sky pixels at a cloud's edge use the same field as the cloud. Layer 0 (nearest) wins overlaps."""
    H = res * 9 // 16
    f = layer.shape[0] // H
    blk = layer[:H * f, :res * f].reshape(H, f, res, f).swapaxes(1, 2).reshape(H, res, f * f)
    out = np.zeros((H, res), int)
    keys = sorted(k for k in cfg.get("snap_inputs", []) if k.startswith("clouds"))
    for li in reversed(range(len(keys))):
        m = (blk == li).sum(-1) * 2 > f * f
        for _ in range(amp + 1):
            m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
        out[m] = int(round(-offs[keys[li]] * H))   # a negative offset moves the cloud right
    return out


def finish_frames(a):
    """Finish every rendered frame with the scene's export preset at 320 and 640, and record per-frame traces for
    the metrics. `lock`: None (each frame on its own, the unchanged pipeline) or "frame0" (palettes from frame 0)."""
    from PIL import Image
    d = infra.BUILDS / a.scene / f"anim-{a.anim}"
    man = json.loads((d / "manifest.json").read_text())
    presets = json.loads((infra.STUDIO / f"scenes/{a.scene}/finish.json").read_text())
    pname = a.preset or presets["_export"]["preset"]
    pr = presets[pname]
    rs = finish.RoleSet(man.get("roles"), presets.get("_roles"))
    sun = man["sun_screen"]
    frames = sorted(int(k) for k in man["frames"])
    out = d / f"finish-{a.tag}"
    if out.exists():
        raise SystemExit(f"{out} exists")
    tg = {320: {"ss": ("ss", 4)}, 640: {"ss": ("ss", 2)}}
    shared = {}   # palettes carried from frame to frame when locked
    cfg = json.loads((d / "animation.json").read_text())
    rec = {"preset": pname, "parameters": pr, "lock": a.lock, "warp_follow": a.warp_follow, "frames": frames,
           "timings_s": {}, "outputs": {}}
    for res in (320, 640):
        (out / str(res)).mkdir(parents=True)
    tr_store = {320: [], 640: []}
    for i in frames:
        img, role, acc, glint, layer = load_frame(d, i)
        offs = man["frames"][str(i)]["offsets"]
        t = time.perf_counter()
        for res in (320, 640):
            cache = {"ss": (img, role, acc)}
            trace = {}
            wdx = None
            if a.warp_follow and layer is not None and pr.get("edge_warp"):
                wdx = warp_shift(layer, offs, cfg, res, max(1, round(pr["edge_warp"]["amp"] * res / 320)))
            fin, info = finish.finish(None, pr, res, "ss", cache, tg, sun, rs, trace=trace,
                                      lock=shared if a.lock else None, warp_dx=wdx)
            Image.fromarray(fin).save(out / f"{res}/f{i:05d}.png")
            f = 1280 // res
            g = glint[:180 * (res // 320) * f, :].reshape(180 * res // 320, f, res, f).mean((1, 3)) > 0.2
            np.savez_compressed(out / f"{res}/t{i:05d}.npz", role=trace["role"], glint=g,
                                pre=trace["pre_continuous"], protect=trace["protect"])
            rec["outputs"][f"{res}/{i}"] = infra.pixel_sha256(out / f"{res}/f{i:05d}.png")
        rec["timings_s"][str(i)] = round(time.perf_counter() - t, 3)
    infra.write_json(out / "finish.json", rec)
    print(out)
    return out
