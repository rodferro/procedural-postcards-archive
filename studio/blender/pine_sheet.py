"""Pine variation sheets: rows of generator variants rendered at the projected sizes they have in a picture.

Every tree is normalised to the same height so shapes compare directly. An orthographic camera renders the same grid
at several resolutions (tree height in pixels: framing trees down to the smallest shoreline trees), lit by the scene's
low back light and, for the largest size, by a side light that shows the cluster structure."""
import json, math
from pathlib import Path
import numpy as np
import bpy
from blender import util, runtime
from blender.assets import pine
from blender.environment import sky
from lib.streams import resolve

H = 14.0          # every tree's height in metres
CELL = 1.25       # cell size / H


def rows(r):
    near = dict(detail=1)
    sh = r["vegetation"]["shoreline"]["pine"]
    return [
        ("framing defaults, six seeds", [dict(near) for _ in range(6)]),
        ("shape range: slender, broad, irregular tiers, gappy, windswept, young",
         [dict(near, width=0.17, whorls=16), dict(near, width=0.36, whorls=10),
          dict(near, whorl_jitter=0.95, whorls=10), dict(near, gap=0.32, tooth=0.5),
          dict(near, asymmetry=0.45, lean=0.06), dict(near, taper=0.75, whorls=8, crown_base=0.02, width=0.3)]),
        ("in-scene framing pines (recipe parameters)", [dict(near, **f["pine"]) for f in r["vegetation"]["framing"]]
         + [dict(near, **f["pine"]) for f in r["vegetation"]["framing"]]),
        ("shoreline pines (detail 0), six seeds", [dict(sh, width=w) for w in (0.22, 0.26, 0.3, 0.24, 0.32, 0.28)]),
        ("silhouette representation (two crossed outline cards), six seeds",
         [dict(sh, width=w, silhouette=True) for w in (0.22, 0.26, 0.3, 0.24, 0.32, 0.28)]),
    ]


def run(scene, r, out):
    seed = resolve(r, "studies.pines")
    g = np.random.default_rng(seed)
    col = util.collection("pines")
    vm = r["vegetation"]["material"]
    pm, n, shader, o = pine.material("pine")
    n.put(shader, o.inputs["Surface"])
    grid = rows(r)
    ncols = max(len(t) for _, t in grid)
    labels = []
    for ri, (label, trees) in enumerate(grid):
        labels.append(label)
        for ci, params in enumerate(trees):
            p = {**vm, **params, "height": H}
            make = pine.silhouette if p.pop("silhouette", False) else pine.generate
            geo = make(p, np.random.default_rng(g.integers(1, 2**63)))
            me = util.mesh_data(f"pine_{ri}_{ci}", geo["verts"], geo["faces"], geo["colors"])
            me.materials.append(pm)
            util.obj(f"pine_{ri}_{ci}", me, col, "studies.pines", "tree_near",
                     location=((ci + 0.5) * CELL * H, 0, (len(grid) - 1 - ri) * CELL * H + 0.1 * H),
                     rotation_z=float(g.uniform(0, 6.283)))
    W, Ht = ncols * CELL * H, len(grid) * CELL * H
    cam = bpy.data.cameras.new("sheet")
    cam.type = "ORTHO"
    cam.ortho_scale = W
    cam.sensor_fit = "HORIZONTAL"
    co = bpy.data.objects.new("sheet", cam)
    co.location = (W / 2, -200, Ht / 2)
    co.rotation_euler = (math.radians(90), 0, 0)
    scene.collection.objects.link(co)
    scene.camera = co
    timings, files = {}, {}
    sun = sky.build(dict(r["sky"], disc_deg=0.0, glow_strength=0.0), col, "studies.sky")
    sun_obj = bpy.data.objects["sun"]
    # tree height in pixels -> render width
    sizes = [96, 40, 16, 8]
    for px in sizes:
        w = int(round(px * W / H)); h = int(round(px * Ht / H))
        f = out / f"raw/pines-{px}px-scene-light.png"
        timings[f"pines_{px}px"] = runtime.render(scene, f, (w, h), samples=48)
        files[f"{px}px-scene-light"] = str(f.relative_to(out))
    # side light: sun front-left, 30 degrees up, behind the camera
    sun_obj.rotation_euler = util.look_dir_euler([-v for v in util.sun_vector(-130, 30)])
    f = out / "raw/pines-96px-side-light.png"
    timings["pines_96px_side"] = runtime.render(scene, f, (int(96 * W / H), int(96 * Ht / H)), samples=48)
    files["96px-side-light"] = str(f.relative_to(out))
    return {"timings_s": timings, "files": files, "row_labels": labels, "seed": seed, "sizes_px": sizes,
            "cell_m": CELL * H, "tree_height_m": H}
