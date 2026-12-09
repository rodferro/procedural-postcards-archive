"""Pixel-art finishing (milestone 1B): saved render passes in, finished PNGs out. Host-side NumPy only.

Input is a `passes` build: per render an .npz with `combined` (scene-linear Rec.709), `role` (semantic role),
`accent` (rim-highlight AOV) and `depth`. Nothing here re-renders; every step is a small explicit function of those
arrays and the preset's parameters, so a finish is deterministic and recorded in finish.json.

Colour: combined -> display sRGB with the sRGB transfer function, clipped (exactly Blender's Standard view; checked
against Blender's PNGs to within 1 level). All palette work happens in display space, converted to OKLab for
distances, grading and clustering. Output is 8-bit sRGB PNG.

Steps, in order (a preset turns each on or off):
  reduce     supersampled input only: role-aware block reduction. A block takes its majority role; flat roles take the
             most frequent colour among those pixels (authored tones survive, no blended edge colours), sky and water
             take the mean (their gradients and reflections are continuous); accent pixels win a block they cover
             enough of.
  legacy     F0: the WebGL treatment, 13 levels per channel and a global 4x4 Bayer dither.
  grade      colour function on the whole image, so the lake's reflections move with what they reflect: greens toward
             sage and olive (OKLab chroma and hue), plus a role-based darkening of the framing pines.
  snap       flat roles snap to a per-role palette recovered from the supersampled render (k-means in OKLab seeded
             with its most frequent colours, so it lands on the authored tones); accents are protected.
  continuous sky and water get their own small palettes (deterministic k-means); optional ordered dither only
             within `dither_width` of the midpoint between two palette colours, so it appears in transitions only.
  edge_warp  1D, after `continuous`: sky and cloud colour edges are displaced by a small integer offset field (value
             noise, quantised), so long smooth contours break into stepped, clustered pixel edges; flat interiors
             are unchanged and a clear zone around the sun keeps the disc whole.
  sun_halo   1D, after `edge_warp`: a small stepped halo of authored rings (cream core, then lighter sky blues) on
             sky pixels around the sun, only where a ring is lighter than the pixel, with noise-jittered edges.
  cleanup    isolated single pixels inside flat regions, horizontal water singletons, and a bank majority filter.
  rim        1D, last: a continuous screen-space rim on the near pines. A pine pixel whose neighbour one step toward
             the sun (8 directions) is not pine takes an authored rim tone, by distance from the sun. Needs the sun's
             screen position from the passes manifest (1D builds record it).
Glints (the water glitter AOV, 1D) are merged into the accent mask, so they are protected like the rim accents.
"""
import json, time
import numpy as np
from PIL import Image

from .roles import ROLES
FLAT = [1, 2, 3, 4, 5, 7, 8, 9, 10]
BAYER = np.array([0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], float).reshape(4, 4)


def targets(renders):
    """{width: {"native": (render, 1), "ss": (render, factor)}} from a passes build's renders ({name: {size}}):
    native renders are named native-*, supersampled ones ss-*; a supersampled render serves every native width it
    divides by a whole factor (the largest such render is used)."""
    out = {}
    for name, r in sorted(renders.items()):
        if name.startswith("native-"):
            w = r["size"][0]
            out.setdefault(w, {})["native"] = (name, 1)
    for w in out:
        ss = [(r["size"][0] // w, name) for name, r in sorted(renders.items())
              if name.startswith("ss-") and r["size"][0] % w == 0 and r["size"][0] > w]
        if ss:
            f, name = max(ss)
            out[w]["ss"] = (name, f)
    return out


# --- colour ---------------------------------------------------------------------------------------------------
def to_display(lin):
    l = np.clip(lin, 0, 1)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055)


def srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def oklab(rgb):
    """Display sRGB 0..1 (..., 3) -> OKLab."""
    l = srgb_to_lin(rgb)
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(l @ M1.T) @ M2.T


def from_oklab(lab):
    M2i = np.array([[1.0, 0.3963377774, 0.2158037573], [1.0, -0.1055613458, -0.0638541728],
                    [1.0, -0.0894841775, -1.2914855480]])
    M1i = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965],
                    [-0.0041960863, -0.7034186147, 1.7076147010]])
    l = (lab @ M2i.T) ** 3 @ M1i.T
    return to_display(l)


def u8(rgb):
    return (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)


def codes(img):
    i = img.astype(np.int64)
    return i[..., 0] << 16 | i[..., 1] << 8 | i[..., 2]


def decode(c):
    return np.stack([(c >> 16) & 255, (c >> 8) & 255, c & 255], -1).astype(np.uint8)


# --- steps ----------------------------------------------------------------------------------------------------
def _mode(c, valid):
    """Most frequent value per row of c (N, k) among valid entries (ties: first in sorted order)."""
    c = np.where(valid, c, -1 - np.arange(c.shape[1])[None, :])
    eq = (c[:, :, None] == c[:, None, :]).sum(-1)
    eq = np.where(valid, eq, -1)
    return c[np.arange(len(c)), eq.argmax(1)]


def reduce(img, role, accent, f, accent_cover=0.2, continuous=(0, 6)):
    H, W = role.shape
    h, w = H // f, W // f
    blk = lambda a: a[:h * f, :w * f].reshape(h, f, w, f, *a.shape[2:]).swapaxes(1, 2).reshape(h * w, f * f, *a.shape[2:])
    c, r, acc, rgb = blk(codes(img)), blk(role.astype(np.int64)), blk(accent), blk(img.astype(float))
    counts = np.stack([(r == k).sum(1) for k in range(len(ROLES))], 1)
    maj = counts.argmax(1)
    inrole = r == maj[:, None]
    out = _mode(c, inrole)
    mean = (rgb * inrole[..., None]).sum(1) / inrole.sum(1, keepdims=True)
    cont = np.isin(maj, continuous)
    out = np.where(cont, codes(u8(mean / 255)), out)
    a_cov = (acc > 0.5).mean(1)
    a_on = a_cov >= accent_cover
    if a_on.any():
        out[a_on] = _mode(c[a_on], acc[a_on] > 0.5)
    return decode(out.reshape(h, w)), maj.reshape(h, w).astype(np.uint8), a_cov.reshape(h, w)


def legacy(img, levels=13):
    a = img.astype(float) / 255
    h, w = a.shape[:2]
    d = (BAYER[(h - 1 - np.arange(h))[:, None] % 4, np.arange(w)[None, :] % 4] + 0.5) / 16
    return u8(np.floor(a * levels + d[..., None]) / levels)


def grade(img, role, g):
    lab = oklab(img.astype(float) / 255)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C, h = np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360
    h0, h1 = g["green_hue"]
    soft = g.get("hue_soft", 15.0)
    wgt = np.clip((h - h0 + soft) / soft, 0, 1) * np.clip((h1 + soft - h) / soft, 0, 1)
    C = C * (1 + (g["chroma"] - 1) * wgt)
    h = h + g.get("hue_shift", 0.0) * wgt
    L = L + g.get("lift", 0.0) * wgt
    near = role == ROLES["tree_near"]
    L = np.where(near, L * g.get("near_value", 1.0), L)
    C = np.where(near, C * g.get("near_chroma", 1.0), C)
    hr = np.radians(h)
    return u8(from_oklab(np.stack([L, C * np.cos(hr), C * np.sin(hr)], -1)))


def kmeans(lab, init, iters=12):
    cen = init.copy()
    for _ in range(iters):
        lbl = ((lab[:, None, :] - cen[None]) ** 2).sum(-1).argmin(1)
        for k in range(len(cen)):
            m = lbl == k
            if m.any():
                cen[k] = lab[m].mean(0)
    return cen


def role_palettes(img, role, max_colors, min_share):
    """Per flat role: k-means seeded with its most frequent colours (each at least min_share of the role)."""
    pals = {}
    for r in FLAT:
        m = role == r
        if m.sum() < 50:
            continue
        u, n = np.unique(codes(img)[m], return_counts=True)
        o = np.argsort(-n, kind="stable")
        keep = o[n[o] >= min_share * m.sum()][:max_colors]
        if not len(keep):
            keep = o[:1]
        seeds = oklab(decode(u[keep]).astype(float) / 255)
        lab = oklab(img[m].astype(float) / 255)
        pals[r] = kmeans(lab, seeds)
    return pals


def small_palette(lab, k):
    """Snap a few accent pixels to k colours of their own (k-means seeded along lightness)."""
    k = min(k, len(lab))
    order = np.argsort(lab[:, 0], kind="stable")
    pal = kmeans(lab, lab[order[((np.arange(k) + 0.5) / k * len(order)).astype(int)]].copy())
    return pal[((lab[:, None] - pal[None]) ** 2).sum(-1).argmin(1)]


def snap(img, role, protect, pals):
    out = img.copy()
    for r, pal in pals.items():
        m = (role == r) & ~protect
        if not m.any():
            continue
        lab = oklab(img[m].astype(float) / 255)
        out[m] = u8(from_oklab(pal[((lab[:, None] - pal[None]) ** 2).sum(-1).argmin(1)]))
    return out


def quantize_role(img, role, r, k, width, keep_err=0.0):
    m = role == r
    if m.sum() < k:
        return img
    lab = oklab(img[m].astype(float) / 255)
    order = np.argsort(lab[:, 0], kind="stable")      # luminance-ordered seeds: deterministic, spread along L
    init = lab[order[((np.arange(k) + 0.5) / k * len(order)).astype(int)]]
    pal = kmeans(lab, init)
    d = ((lab[:, None] - pal[None]) ** 2).sum(-1)
    o = np.argsort(d, 1)
    p1, p2 = pal[o[:, 0]], pal[o[:, 1]]
    choice = p1
    if width > 0:
        v = p2 - p1
        t = ((lab - p1) * v).sum(1) / np.maximum((v * v).sum(1), 1e-9)
        prob = np.clip((t - (0.5 - width / 2)) / width, 0, 1) * 0.5
        H = role.shape[0]
        yy, xx = np.nonzero(m)
        b = (BAYER[(H - 1 - yy) % 4, xx % 4] + 0.5) / 16
        choice = np.where((prob > b)[:, None], p2, p1)
    if keep_err:   # small accents the palette can't hold (the sun disc) get a small palette of their own
        far = np.sqrt(((lab - p1) ** 2).sum(1)) > keep_err
        if far.any():
            choice = choice.copy()
            choice[far] = small_palette(lab[far], 3)
    out = img.copy()
    out[m] = u8(from_oklab(choice))
    return out


def _shift(a, dy, dx, fill):
    out = np.full_like(a, fill)
    H, W = a.shape[:2]
    out[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = a[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
    return out


NB8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def cleanup(img, role, protect, c):
    out = img.copy()
    stats = {}
    if c.get("singletons"):
        # a pixel unlike all 8 neighbours, inside one flat region (all neighbours share its role): a speck. Silhouette
        # tips and 1-px lines sit on a role boundary or touch their own colour, so they are kept.
        code = codes(out)
        nc = np.stack([_shift(code, dy, dx, -1) for dy, dx in NB8], -1)
        nr = np.stack([_shift(role.astype(np.int64), dy, dx, -1) for dy, dx in NB8], -1)
        lone = (nc != code[..., None]).all(-1) & (nr == role[..., None]).all(-1) & np.isin(role, c.get("singleton_roles", FLAT)) & ~protect
        maj = _mode(nc.reshape(-1, 8), np.ones((nc.size // 8, 8), bool)).reshape(code.shape)
        code = np.where(lone, maj, code)
        out = decode(code)
        stats["singletons_removed"] = int(lone.sum())
    if c.get("small_clusters"):
        # 4-connected clusters of 1-2 pixels of one colour inside a flat role (bright specks on the canopy, for
        # example) take the most common other colour around them; accents and role boundaries are left alone
        roles = c["small_clusters"]["roles"]
        code = codes(out)
        N4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        same = np.stack([_shift(code, dy, dx, -1) == code for dy, dx in N4], -1)
        n_same = same.sum(-1)
        nb_n = np.stack([_shift(n_same, dy, dx, 0) for dy, dx in N4], -1)
        pair = (n_same == 1) & ((same & (nb_n == 1)).any(-1))
        small = (n_same == 0) | pair
        nr = np.stack([_shift(role.astype(np.int64), dy, dx, -1) for dy, dx in NB8], -1)
        inside = (nr == role[..., None]).all(-1) & np.isin(role, roles) & ~protect
        fix = small & inside
        nc = np.stack([_shift(code, dy, dx, -1) for dy, dx in NB8], -1)
        other = (nc != code[..., None]) & (nc >= 0)
        maj = _mode(nc.reshape(-1, 8), other.reshape(-1, 8)).reshape(code.shape)
        fix &= maj >= 0
        out = decode(np.where(fix, maj, code))
        stats["small_clusters_fixed"] = int(fix.sum())
    for _ in range(c.get("water_horizontal", 0)):
        code = codes(out)
        l, r_ = _shift(code, 0, 1, -1), _shift(code, 0, -1, -1)
        w = role == ROLES["water"]
        fix = w & _shift(w, 0, 1, False) & _shift(w, 0, -1, False) & (l == r_) & (l != code) & ~protect
        out = decode(np.where(fix, l, code))
        stats["water_fixed"] = stats.get("water_fixed", 0) + int(fix.sum())
    if c.get("water_hmode"):
        # horizontal mode filter inside the water: reflections break into short horizontal runs (ripple strokes)
        r_ = c["water_hmode"] // 2
        code = codes(out)
        w = role == ROLES["water"]
        nc = np.stack([_shift(code, 0, dx, -1) for dx in range(-r_, r_ + 1)], -1)
        nw = np.stack([_shift(w, 0, dx, False) for dx in range(-r_, r_ + 1)], -1)
        maj = _mode(nc.reshape(-1, 2 * r_ + 1), nw.reshape(-1, 2 * r_ + 1)).reshape(code.shape)
        fix = w & ~protect & (maj >= 0)
        out = decode(np.where(fix, maj, code))
    for _ in range(c.get("bank_majority", 0)):
        code = codes(out)
        nb = NB8 + [(0, 0)]
        nc = np.stack([_shift(code, dy, dx, -1) for dy, dx in nb], -1)
        nr = np.stack([_shift(role.astype(np.int64), dy, dx, -1) for dy, dx in nb], -1)
        bank = role == ROLES["bank"]
        maj = _mode(nc.reshape(-1, 9), (nr == ROLES["bank"]).reshape(-1, 9)).reshape(code.shape)
        out = decode(np.where(bank & ~protect & (maj >= 0), maj, code))
    return out, stats


def edge_warp(img, role, w, scale, sun=None):
    from blender import noise as vn     # pure NumPy value noise, shared with the generators
    roles = [ROLES[r] for r in w.get("roles", ["sky", "cloud"])]
    H, W = role.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    s_ = w["scale_px"] * scale            # feature size of the offset field, in output pixels
    amp = max(1, round(w["amp"] * scale))
    off = []
    for k in (0, 1):
        f = vn.value2(xx / s_, yy / (s_ * w.get("aspect", 1.0)), w.get("seed", 0) + 977 * k)
        off.append(np.clip(np.rint((f * 2 - 1) * amp * w.get("gain", 1.6)), -amp, amp).astype(int))
    sy, sx = np.clip(yy.astype(int) + off[0], 0, H - 1), np.clip(xx.astype(int) + off[1], 0, W - 1)
    m = np.isin(role, roles) & np.isin(role[sy, sx], roles)
    if sun is not None and w.get("sun_clear"):
        cx, cy = sun[0] * W, (1 - sun[1]) * H
        r = w["sun_clear"] * H
        m &= np.hypot(xx - cx, yy - cy) > r
        m &= np.hypot(sx - cx, sy - cy) > r
    out = img.copy()
    out[m] = img[sy[m], sx[m]]
    return out, int((out != img).any(-1).sum())


def sun_halo(img, role, h, scale, sun):
    """1D: a small stepped halo around the sun disc. Rings (outermost first) of authored colours, a cream core then
    lighter sky blues, applied to the halo's roles only where the ring colour is lighter than the pixel (OKLab L),
    so the disc and anything brighter stay. Ring edges use a quantised value-noise offset field, like `edge_warp`."""
    from blender import noise as vn
    H, W = role.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    s_ = h.get("scale_px", 3) * scale
    amp = h.get("jitter", 1.5) * scale
    off = [np.rint((vn.value2(xx / s_, yy / s_, h.get("seed", 0) + 977 * k) * 2 - 1) * amp) for k in (0, 1)]
    cx, cy = sun[0] * W, (1 - sun[1]) * H
    d = np.hypot(xx + off[1] - cx, yy + off[0] - cy) / H
    m = np.isin(role, [ROLES[r] for r in h.get("roles", ["sky"])])
    L = oklab(img.astype(float) / 255)[..., 0]
    hexrgb = lambda c: np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.uint8)
    out = img.copy()
    for ring in h["rings"]:   # outermost first; inner rings overwrite
        c = hexrgb(ring["color"])
        cl = oklab(c[None].astype(float) / 255)[0, 0]
        sel = m & (d <= ring["r"]) & (L < cl)
        out[sel] = c
    return out, int((out != img).any(-1).sum())


def rim(img, role, r, sun):
    H, W = role.shape
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = sun[0] * W, (1 - sun[1]) * H
    dx, dy = cx - xx, cy - yy
    d = np.hypot(dx, dy)
    k = r.get("diagonal", 0.38)
    stx = np.where(np.abs(dx) > k * d, np.sign(dx), 0).astype(int)
    sty = np.where(np.abs(dy) > k * d, np.sign(dy), 0).astype(int)
    pine = np.isin(role, [ROLES["tree_near"], ROLES["trunk"]])
    edge = np.zeros_like(pine)
    for i in range(1, r.get("width", 1) + 1):
        ny, nx = yy + i * sty, xx + i * stx
        inside = (ny >= 0) & (ny < H) & (nx >= 0) & (nx < W)
        nb = pine[np.clip(ny, 0, H - 1), np.clip(nx, 0, W - 1)]
        edge |= inside & ~nb
    edge &= (role == ROLES["tree_near"]) & (yy < H * (1 - r.get("min_y", 0.0)))
    dist = d / H
    hexrgb = lambda c: np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.uint8)
    # branch tips: rim pixels that are also open above take the brighter `tip_colors` (light catching the tips)
    tip = edge & (yy > 0) & ~pine[np.clip(yy - 1, 0, H - 1), xx] if r.get("tip_colors") else np.zeros_like(edge)
    out = img.copy()
    n = 0
    for i, upto in enumerate(r["reach"]):   # tones by distance from the sun, in screen heights
        sel = edge & (dist <= upto)
        out[sel & ~tip] = hexrgb(r["colors"][i])
        if r.get("tip_colors"):
            out[sel & tip] = hexrgb(r["tip_colors"][i])
        n += int(sel.sum())
        edge &= ~sel
    return out, n


# --- driver ---------------------------------------------------------------------------------------------------
def load(passes_dir, name):
    d = np.load(passes_dir / f"{name}.npz")
    acc = d["accent"]
    if "glint" in d.files:   # 1D: sun glitter sparkles are protected like accents (zero in earlier scenes)
        acc = np.maximum(acc, d["glint"])
    return u8(to_display(d["combined"])), d["role"], acc


def finish(passes_dir, preset, res, source, cache, tg, sun=None):
    name, f = tg[res][source]
    if name not in cache:
        cache[name] = load(passes_dir, name)
    img, role, acc = cache[name]
    info = {"input": name, "factor": f}
    if f > 1:
        img, role, acc = reduce(img, role, acc, f, **preset.get("reduce", {}))
    if preset.get("legacy"):
        return legacy(img, **preset["legacy"]), info
    protect = acc >= preset.get("protect_accent", 0.2)
    info["accent_pixels"] = int(protect.sum())
    if preset.get("grade"):
        img = grade(img, role, preset["grade"])
    if preset.get("snap"):
        key = ("pal", json.dumps(preset.get("grade")), json.dumps(preset["snap"]))
        if key not in cache:   # palettes come from the supersampled render, so both resolutions share them
            ss_name = max((v["ss"] for v in tg.values() if "ss" in v), key=lambda t: t[1])[0]
            s_img, s_role, _ = cache.setdefault(ss_name, load(passes_dir, ss_name))
            if preset.get("grade"):
                s_img = grade(s_img, s_role, preset["grade"])
            cache[key] = role_palettes(s_img, s_role, preset["snap"]["max_colors"], preset["snap"]["min_share"])
        img = snap(img, role, protect, cache[key])
    for rname, q in (preset.get("continuous") or {}).items():
        img = quantize_role(img, role, ROLES[rname], q["colors"], q.get("dither_width", 0.0), q.get("keep_err", 0.0))
    if preset.get("edge_warp"):
        img, info["edge_warp_px"] = edge_warp(img, role, preset["edge_warp"], res / 320, sun)
    if preset.get("sun_halo") and sun is not None:
        img, info["sun_halo_px"] = sun_halo(img, role, preset["sun_halo"], res / 320, sun)
    if preset.get("cleanup"):
        img, st = cleanup(img, role, protect, preset["cleanup"])
        info.update(st)
    if preset.get("accent_colors") and protect.any():   # protected accents: their own small palette
        img = img.copy()
        img[protect] = u8(from_oklab(small_palette(oklab(img[protect].astype(float) / 255), preset["accent_colors"])))
    if preset.get("rim"):
        if sun is None:   # passes built before 1D don't record the sun's screen position
            info["rim_skipped"] = "no sun_screen in the passes manifest"
        else:
            img, info["rim_px"] = rim(img, role, preset["rim"], sun)
    return img, info


def run(a):
    from .infra import BUILDS, STUDIO, sha256, write_json, utc_now, new_build
    scene = a.scene
    passes_dir = BUILDS / scene / a.passes / "passes"
    presets = json.loads((STUDIO / f"scenes/{scene}/finish.json").read_text())
    for item in a.set:
        k, _, v = item.partition("=")
        node = presets
        ks = k.split(".")
        for x in ks[:-1]:
            node = node[x]
        node[ks[-1]] = json.loads(v)
    out = new_build(scene, f"finish-{a.build_id}" if a.build_id else None)
    names = a.preset or [k for k in presets if not k.startswith("_")]
    pman = json.loads((BUILDS / scene / a.passes / "manifest.json").read_text())
    tg = targets(pman["renders"])
    sun = pman.get("sun_screen")
    record = {"schema": 1, "started_utc": utc_now(), "passes_build": a.passes,
              "passes_manifest_sha256": sha256(BUILDS / scene / a.passes / "manifest.json"),
              "inputs": {p.name: sha256(p) for p in sorted(passes_dir.glob("*.npz"))},
              "presets": {n: presets[n] for n in names}, "overrides": a.set, "outputs": {}, "timings_s": {}}
    cache = {}
    (out / "final").mkdir()
    (out / "x").mkdir()
    for n in names:
        for res in sorted(tg):
            for source in sorted(tg[res]):
                t = time.perf_counter()
                img, info = finish(passes_dir, presets[n], res, source, cache, tg, sun)
                tag = f"{n}-{source}-{res}"
                Image.fromarray(img).save(out / f"final/{tag}.png")
                k = 1280 // img.shape[1]
                Image.fromarray(img).resize((img.shape[1] * k, img.shape[0] * k), Image.NEAREST).save(out / f"x/{tag}-x{k}.png")
                info["colors"] = int(len(np.unique(codes(img))))
                info["sha256"] = sha256(out / f"final/{tag}.png")
                record["outputs"][tag] = info
                record["timings_s"][tag] = round(time.perf_counter() - t, 3)
    record["finished_utc"] = utc_now()
    write_json(out / "finish.json", record)
    print(out)
    return out


def export(a):
    """Copy one finished image out under an unambiguous name, with a nearest-neighbour enlargement and a record:
    <scene>_<preset>_<source>_<w>x<h>.png and ..._x<k>.png. Defaults come from finish.json "_export"."""
    from .infra import BUILDS, STUDIO, sha256, write_json, utc_now
    scene = a.scene
    d = json.loads((STUDIO / f"scenes/{scene}/finish.json").read_text())["_export"]
    preset, source, res, scale = a.preset or d["preset"], a.source or d["source"], a.res or d["res"], a.scale or d["scale"]
    rec = json.loads((BUILDS / scene / a.finish / "finish.json").read_text())
    tag = f"{preset}-{source}-{res}"
    if tag not in rec["outputs"]:
        raise SystemExit(f"{a.finish} has no {tag}; available: {sorted(rec['outputs'])}")
    src = BUILDS / scene / a.finish / f"final/{tag}.png"
    if sha256(src) != rec["outputs"][tag]["sha256"]:
        raise SystemExit(f"{src} does not match its recorded hash")
    im = Image.open(src)
    out = BUILDS / scene / "exports" / (a.name or f"{a.finish}-{tag}")
    if out.exists():
        raise SystemExit(f"{out} exists")
    out.mkdir(parents=True)
    base = f"{scene}_{preset}_{source}_{im.width}x{im.height}"
    im.save(out / f"{base}.png")
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(out / f"{base}_x{scale}.png")
    write_json(out / "export.json", {"exported_utc": utc_now(), "finish_build": a.finish, "preset": preset,
                                     "preset_parameters": rec["presets"][preset], "source": source, "size": [im.width, im.height],
                                     "scale": scale, "passes_build": rec["passes_build"],
                                     "files": {p.name: sha256(p) for p in sorted(out.glob("*.png"))}})
    print(out)
