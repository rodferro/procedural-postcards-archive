"""Stability metrics for a finished animation (Phase 3, Part B): `studio.py anim-metrics --anim ID --tag NAME`.

Inputs: a finish-<tag> folder of lib/animate.finish_frames (frames at 320 and 640, plus per-frame traces: the role
map, the glitter mask and the image before the continuous palettes). Each motion rate (animation.json "rates",
e.g. 30, 15, 10 fps) is measured on its own frames: every (30 / rate)th frame, each held for that many video frames.

Regions, at each frame k:
- **static:** every role but sky, cloud and water, from the frame-0 role map, less two groups reported on their own:
  **occlusion** (pixels whose role changes during the clip, e.g. a peak edge a cloud passes behind) and
  **shore_glitter** (static pixels a glitter accent ever takes over: shoreline blocks with a sparkle in them);
- **sun:** within 0.075 screen heights of the sun;
- **sky** and **cloud:** by the role at frame k, outside the sun region;
- **glitter:** the union over the clip of the glint and protected water pixels, dilated by 1 px;
- **water:** the rest of the water.

Metrics:
- **changes:** a pixel changes at k if its colour differs from frame k-1.
- **static stability:** the number of changes per static pixel (the target is 0).
- **flicker:** a change that returns to the previous colour within 1 or 2 frames (A-B-A, A-B-B-A). Reported per
  region and per frame, and as flickers per 1000 region pixels per second.
- **explained fraction:** the share of changes whose new colour equals the previous frame's colour one pixel
  upstream of the known motion. Clouds move right; water carries ripples toward the viewer, a leftward ripple drift
  and rightward cloud reflections. The same test against any of the 8 neighbours is given for comparison.
- **unexplained clusters:** the median size of the 4-connected groups of changes that don't match the motion.
- **water: motion / threshold flip / other.** Every water change falls in one group:
  - *motion:* matches the motion, as above;
  - *threshold flip:* no motion match, while the colour before the water palette moved less than FLIP_DE in OKLab
    (the input barely moved but the output crossed a palette boundary: what only state across frames could hold);
  - *other:* the rest.
"""
import json
import numpy as np
from PIL import Image, ImageDraw
from . import finish as F, infra

FLIP_DE = 0.01
SUN_R = 0.075
DIRS = {"sky": [(0, 1)], "cloud": [(0, 1)], "water": [(1, 0), (0, -1), (0, 1), (1, 1), (1, -1)]}
ANY = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)]
REGIONS = ["static", "occlusion", "shore_glitter", "sun", "sky", "cloud", "water", "glitter"]


def _shift(a, dy, dx, fill):
    out = np.full_like(a, fill)
    H, W = a.shape[:2]
    out[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = a[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
    return out


def matched(new, old, dirs):
    """new[y, x] == old[y - dy, x - dx] for some (dy, dx): the colour came from one pixel upstream."""
    m = np.zeros(new.shape, bool)
    for dy, dx in dirs:
        m |= new == _shift(old, dy, dx, -1)
    return m


def components(mask):
    """Sizes of the 4-connected components of a boolean mask (label propagation; masks here are sparse)."""
    lab = np.where(mask, np.arange(mask.size).reshape(mask.shape) + 1, 0)
    while True:
        nb = [_shift(lab, dy, dx, 0) for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        m = np.maximum.reduce([lab] + nb)
        new = np.where(mask, m, 0)
        if (new == lab).all():
            break
        lab = new
    return np.unique(lab[mask], return_counts=True)[1]


def load(fd, res, frames):
    seq, role, glint, pre, prot = [], [], [], [], []
    for i in frames:
        seq.append(F.codes(np.array(Image.open(fd / f"{res}/f{i:05d}.png"))))
        t = np.load(fd / f"{res}/t{i:05d}.npz")
        role.append(t["role"]); glint.append(t["glint"]); pre.append(t["pre"]); prot.append(t["protect"])
    return np.stack(seq), np.stack(role), np.stack(glint), np.stack(pre), np.stack(prot)


def measure(seq, role, glint, pre, prot, rs, sun, rate):
    K, H, W = seq.shape
    yy, xx = np.mgrid[0:H, 0:W]
    sunm = np.hypot(xx - sun[0] * W, yy - (1 - sun[1]) * H) <= SUN_R * H
    sky, cloud, water = rs.id["sky"], rs.id["cloud"], rs.id["water"]
    static0 = ~np.isin(role[0], [sky, cloud, water])
    occl = static0 & (role != role[0]).any(0)          # a static role at frame 0 that something passes over
    shore = static0 & prot.any(0)                       # glitter accents that take over shoreline blocks
    static = static0 & ~occl & ~shore
    g = (glint | (prot & (role == water))).any(0)
    glit = g | _shift(g, 1, 0, False) | _shift(g, -1, 0, False) | _shift(g, 0, 1, False) | _shift(g, 0, -1, False)

    def regions(k):
        r = role[k]
        return {"static": static, "occlusion": occl, "shore_glitter": shore, "sun": sunm & ~static0,
                "sky": (r == sky) & ~sunm, "cloud": (r == cloud) & ~sunm, "water": (r == water) & ~glit & ~sunm,
                "glitter": glit & ~static0}

    lab_of = lambda k: F.oklab(pre[k].astype(float) / 255)
    lab_prev = lab_of(0)
    per = {n: {"changes": [], "flicker": [], "explained": [], "explained_any": [], "px": []} for n in REGIONS}
    unexplained_sizes = {n: [] for n in ("sky", "cloud", "water")}
    water_cat = {"motion": 0, "threshold_flip": 0, "other": 0}
    static_count = np.zeros((H, W), int)
    change_map, flicker_map = np.zeros((H, W), int), np.zeros((H, W), int)
    for k in range(1, K):
        lab_k = lab_of(k)
        ch = seq[k] != seq[k - 1]
        back = np.zeros((H, W), bool)
        if k + 1 < K:
            back = seq[k + 1] == seq[k - 1]
            if k + 2 < K:
                back |= (seq[k + 1] == seq[k]) & (seq[k + 2] == seq[k - 1])
        fl = ch & back
        change_map += ch; flicker_map += fl
        static_count += ch & static
        rg = regions(k)
        for n, m in rg.items():
            c = ch & m
            per[n]["changes"].append(int(c.sum())); per[n]["flicker"].append(int((fl & m).sum())); per[n]["px"].append(int(m.sum()))
            if n in DIRS:
                e = matched(seq[k], seq[k - 1], DIRS[n]) & c
                per[n]["explained"].append(int(e.sum()))
                per[n]["explained_any"].append(int((matched(seq[k], seq[k - 1], ANY) & c).sum()))
                un = c & ~e
                if un.any():
                    unexplained_sizes[n].extend(components(un).tolist())
                if n == "water":
                    de = np.sqrt(((lab_k - lab_prev) ** 2).sum(-1))
                    flip = un & (de < FLIP_DE)
                    water_cat["motion"] += int(e.sum()); water_cat["threshold_flip"] += int(flip.sum())
                    water_cat["other"] += int((un & ~flip).sum())
        lab_prev = lab_k
    secs = (K - 1) / rate
    summary = {}
    for n, d in per.items():
        px = max(np.mean(d["px"]), 1)
        s = {"mean_px": round(float(px)), "changes": sum(d["changes"]), "flicker": sum(d["flicker"]),
             "changes_per_1000px_s": round(sum(d["changes"]) / px * 1000 / secs, 2),
             "flicker_per_1000px_s": round(sum(d["flicker"]) / px * 1000 / secs, 2)}
        if n in DIRS:
            s["explained_fraction"] = round(sum(d["explained"]) / max(s["changes"], 1), 3)
            s["explained_any_neighbour"] = round(sum(d["explained_any"]) / max(s["changes"], 1), 3)
            sz = unexplained_sizes[n]
            s["unexplained_cluster_median_px"] = float(np.median(sz)) if sz else 0.0
            s["unexplained_clusters"] = len(sz)
        summary[n] = s
    tot = max(sum(water_cat.values()), 1)
    summary["water"]["categories"] = {k: {"px": v, "share": round(v / tot, 3)} for k, v in water_cat.items()}
    summary["static"]["pixels_ever_changed"] = int((static_count > 0).sum())
    summary["static"]["max_changes_per_pixel"] = int(static_count.max())
    by_role = {}
    for name, rid in rs.id.items():
        m = static & (role[0] == rid)
        if m.any():
            by_role[name] = int((static_count * m).sum())
    summary["static"]["changes_by_role"] = by_role
    series = {n: {"changes": per[n]["changes"], "flicker": per[n]["flicker"]} for n in REGIONS}
    return summary, series, change_map, flicker_map, {"sun": sunm, "glitter": glit, "static": static}


def heatmap(base, counts, label, k=2):
    """Counts per pixel over a dimmed grey frame 0: 1 = blue, rising through yellow to white."""
    g = (base.astype(float).mean(-1) * 0.3)[..., None].repeat(3, -1)
    c = counts.astype(float)
    t = np.clip(np.log1p(c) / np.log1p(max(c.max(), 1)), 0, 1)[..., None]
    ramp = np.where(t < 0.5, (1 - 2 * t) * [40, 90, 255] + 2 * t * [255, 210, 40], (2 - 2 * t) * [255, 210, 40] + (2 * t - 1) * [255, 255, 255])
    out = np.where(c[..., None] > 0, ramp, g).astype(np.uint8)
    im = Image.fromarray(out).resize((out.shape[1] * k, out.shape[0] * k), Image.NEAREST)
    canvas = Image.new("RGB", (im.width, im.height + 22), (20, 20, 20))
    canvas.paste(im, (0, 22))
    ImageDraw.Draw(canvas).text((6, 5), f"{label} (max {int(c.max())})", fill=(230, 230, 230))
    return canvas


def series_plot(series, rate, title, w=900, h=300):
    colours = {"sky": (120, 170, 255), "cloud": (240, 240, 240), "water": (60, 200, 200), "glitter": (255, 210, 60),
               "static": (255, 80, 80), "sun": (255, 150, 220), "occlusion": (200, 120, 255), "shore_glitter": (255, 160, 60)}
    im = Image.new("RGB", (w, h), (20, 20, 20)); d = ImageDraw.Draw(im)
    top = max(max(v["changes"] or [1]) for v in series.values()) or 1
    d.text((8, 6), f"{title}: changed px per frame ({rate} fps; dotted: flicker). Max {top}", fill=(230, 230, 230))
    n = len(next(iter(series.values()))["changes"])
    for name, v in series.items():
        for key, dash in (("changes", False), ("flicker", True)):
            pts = [(40 + (w - 60) * i / max(n - 1, 1), h - 20 - (h - 50) * y / top) for i, y in enumerate(v[key])]
            if len(pts) > 1:
                if dash:
                    for p in pts:
                        d.point(p, fill=colours[name])
                else:
                    d.line(pts, fill=colours[name], width=1)
    x = 40
    for name, c in colours.items():
        d.text((x, h - 16), name, fill=c); x += 80
    return im


def run(a):
    import subprocess
    d = infra.BUILDS / a.scene / f"anim-{a.anim}"
    fd = d / f"finish-{a.tag}"
    man = json.loads((d / "manifest.json").read_text())
    cfg = json.loads((d / "animation.json").read_text())
    rec = json.loads((fd / "finish.json").read_text())
    presets = json.loads((infra.STUDIO / f"scenes/{a.scene}/finish.json").read_text())
    rs = F.RoleSet(man.get("roles"), presets.get("_roles"))
    frames = rec["frames"]
    if frames != list(range(len(frames))):
        raise SystemExit("metrics need contiguous frames from 0")
    fps = cfg["fps"]
    out = {"anim": a.anim, "tag": a.tag, "lock": rec.get("lock"), "frames": len(frames), "fps": fps,
           "flip_de": FLIP_DE, "results": {}}
    rv = fd / "review"; rv.mkdir(exist_ok=True)
    for res in (320, 640):
        seq, role, glint, pre, prot = load(fd, res, frames)
        out["results"][res] = {}
        for rate in cfg["rates"]:
            step = fps // rate
            idx = list(range(0, len(frames), step))
            s, series, cmap, fmap, masks = measure(seq[idx], role[idx], glint[idx], pre[idx], prot[idx], rs, man["sun_screen"], rate)
            out["results"][res][rate] = s
            if rate == fps:
                base = F.decode(seq[0])
                series_plot(series, rate, f"{a.tag} {res}").save(rv / f"series-{res}.png")
                hm = [heatmap(base, cmap, f"{a.tag} {res}: changes per pixel ({len(frames)} frames, {rate} fps)", 2 if res == 640 else 4),
                      heatmap(base, fmap, f"{a.tag} {res}: flickers per pixel", 2 if res == 640 else 4)]
                sheet = Image.new("RGB", (hm[0].width, hm[0].height * 2 + 8), (20, 20, 20))
                sheet.paste(hm[0], (0, 0)); sheet.paste(hm[1], (0, hm[0].height + 8))
                sheet.save(rv / f"heatmaps-{res}.png")
    # looped crops: the same boxes at 640 (x4) and 320 (x8), side by side, every frame at 30 fps
    boxes = json.loads((infra.STUDIO / f"scenes/{a.scene}/animation.json").read_text()).get("review_crops", {})
    if boxes:
        tiles = []
        for name, (x0, y0, x1, y1) in boxes.items():
            row = []
            for res, k in ((640, 4), (320, 8)):
                H, W = res * 9 // 16, res
                row.append((int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H), k, res))
            tiles.append((name, row))
        frames_img = []
        for i in frames:
            ims = {res: Image.open(fd / f"{res}/f{i:05d}.png") for res in (320, 640)}
            parts = []
            for name, row in tiles:
                cs = [ims[res].crop((x0, y0, x1, y1)).resize(((x1 - x0) * k, (y1 - y0) * k), Image.NEAREST) for x0, y0, x1, y1, k, res in row]
                parts.append(cs)
            w = max(c[0].width + c[1].width + 8 for c in parts); h = sum(max(c[0].height, c[1].height) + 8 for c in parts)
            canvas = Image.new("RGB", (w + (w % 2), h + (h % 2)), (20, 20, 20)); y = 0
            for c in parts:
                canvas.paste(c[0], (0, y)); canvas.paste(c[1], (c[0].width + 8, y)); y += max(c[0].height, c[1].height) + 8
            frames_img.append(canvas)
        W_, H_ = frames_img[0].size
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W_}x{H_}",
                              "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv444p",
                              str(rv / "crops-loop.mp4")], stdin=subprocess.PIPE)
        for f in frames_img:
            p.stdin.write(np.asarray(f).tobytes())
        p.stdin.close(); p.wait()
        frames_img[0].save(rv / "crops-loop.gif", save_all=True, append_images=frames_img[1:], duration=33, loop=0)
        out["review_crops"] = boxes
    infra.write_json(fd / "motion.json", out)
    print(json.dumps({r: {rate: {n: {k: v for k, v in s.items() if k in ("changes", "flicker", "flicker_per_1000px_s", "explained_fraction")}
                                 for n, s in rr.items()} for rate, rr in res_.items()} for r, res_ in out["results"].items()}, indent=1)[:4000])
    print(fd / "motion.json")
    return out
