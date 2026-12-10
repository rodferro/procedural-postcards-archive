"""Reproducibility and regression checks (milestone 1C): `studio.py verify --build-id NAME`.

1. Baselines: rebuild each historical milestone recipe and compare decoded-pixel hashes with expected.json.
2. Approved output: build the passes from recipe.json, finish every preset, compare the finished images' pixel hashes.
3. Checks on the approved passes and finish:
   - effects: the water streaks and sun glitter are present (custom AOV coverage within expected.json ranges) and the
     finishing rim is drawn (rim_px of the rim presets), so a threshold change cannot silently disable them;
   - geometry: a preview build and the passes build of recipe.json have identical geometry and placement for every
     component, and each native render's role mask agrees with the supersampled render's, reduced to its size;
   - palette locality: the finishing grade changes only pixels in its green hue window (and the framing-pine role).
Writes builds/<scene>/verify-<id>/report.json; exit status 1 if anything fails. Hashes are expected to hold for the
pinned Blender build on the same platform (CPU rendering); see expected.json "_platform"."""
import json, time
from argparse import Namespace
import numpy as np
from . import build, finish, infra


def _preview(a, recipe, tag):
    return build.run(Namespace(cmd="preview", scene=a.scene, build_id=f"verify-{a.build_id}-{tag}", recipe=recipe,
                               set=[], blender=a.blender, allow_blender_mismatch=a.allow_blender_mismatch))


def run(a):
    sdir = infra.STUDIO / "scenes" / a.scene
    exp = json.loads((sdir / "expected.json").read_text())
    out = infra.new_build(a.scene, f"verify-{a.build_id}")
    rep = {"started_utc": infra.utc_now(), "baselines": {}, "approved": {}, "checks": {}, "warnings": {},
           "timings_s": {}, "failures": []}
    fail = rep["failures"].append

    if not a.skip_baselines:
        for name, b in exp["baselines"].items():
            t = time.perf_counter()
            bd = _preview(a, str(sdir / b["recipe"]), name)
            rep["timings_s"][f"baseline_{name}"] = round(time.perf_counter() - t, 1)
            got = {f: infra.pixel_sha256(bd / "raw" / f) for f in b["pixels"]}
            ok = got == b["pixels"]
            rep["baselines"][name] = {"build": bd.name, "identical": ok}
            rep["warnings"][name] = json.loads((bd / "reports/blender-preview.json").read_text()).get("warnings", [])
            if not ok:
                fail(f"baseline {name} differs from expected pixels")

    # approved output: passes and every finishing preset
    t = time.perf_counter()
    pb = build.run(Namespace(cmd="passes", scene=a.scene, build_id=f"verify-{a.build_id}", recipe=None, set=[],
                             blender=a.blender, allow_blender_mismatch=a.allow_blender_mismatch))
    rep["timings_s"]["passes"] = round(time.perf_counter() - t, 1)
    t = time.perf_counter()
    fb = finish.run(Namespace(scene=a.scene, passes=pb.name, build_id=f"verify-{a.build_id}", preset=None, set=[]))
    rep["timings_s"]["finish_all_presets"] = round(time.perf_counter() - t, 1)
    frec = json.loads((fb / "finish.json").read_text())
    for tag, want in exp["approved"]["finish"].items():
        got = infra.pixel_sha256(fb / "final" / f"{tag}.png")
        rep["approved"][tag] = got == want
        if got != want:
            fail(f"approved output {tag} differs")
    pman = json.loads((pb / "manifest.json").read_text())
    rep["warnings"]["approved"] = json.loads((pb / "reports/blender-passes.json").read_text()).get("warnings", [])
    if rep["warnings"]["approved"]:
        fail("approved recipe has disabled-effect warnings")

    passes_dir = pb / "passes"
    rs = finish.RoleSet(pman.get("roles"), json.loads((sdir / "finish.json").read_text()).get("_roles"))
    tg = finish.targets(pman["renders"])
    ck = rep["checks"]

    # effects present
    ef = exp["checks"]["effects"]
    for name in sorted(pman["renders"]):
        d = np.load(passes_dir / f"{name}.npz")
        role, acc, st = d["role"], d["accent"], d["streak"]
        water = np.isin(role, rs.group("water"))
        acc_px = int((acc > 0.5).sum())
        glint_px = int((d["glint"] > 0.5).sum()) if "glint" in d.files else 0
        streak = float((st[water] > 0.5).mean()) if water.any() else 0.0
        ck[f"effects/{name}"] = {"accent_px": acc_px, "glint_px": glint_px, "streak_fraction_of_water": round(streak, 4)}
        for key, got, what in (("accent_min_px", acc_px, "rim accents"), ("glint_min_px", glint_px, "sun glitter")):
            if key in ef and got < ef[key][name]:
                fail(f"{name}: {what} missing ({got} px < {ef[key][name]})")
        lo, hi = ef.get("streak_fraction_of_water", (0.0, 1.0))   # optional: scenes without water have no streaks
        if not lo <= streak <= hi:
            fail(f"{name}: water streak coverage {streak:.4f} outside {lo}..{hi}")
    for tag, lo in ef.get("rim_min_px", {}).items():   # 1D: the near-pine rim is drawn in finishing
        got = frec["outputs"].get(tag, {}).get("rim_px", 0)
        ck[f"effects/rim/{tag}"] = got
        if got < lo:
            fail(f"{tag}: finishing rim missing ({got} px < {lo})")
    for tag, lo in ef.get("sun_disc_min_px", {}).items():   # Phase 3: the sun disc drawn in finishing
        got = frec["outputs"].get(tag, {}).get("sun_disc_px", 0)
        ck[f"effects/sun_disc/{tag}"] = got
        if got < lo:
            fail(f"{tag}: finishing sun disc missing ({got} px < {lo})")

    # geometry: preview and passes builds agree; native role masks agree with the reduced supersampled ones
    t = time.perf_counter()
    vb = _preview(a, None, "approved-preview")
    rep["timings_s"]["approved_preview"] = round(time.perf_counter() - t, 1)
    vcomp = json.loads((vb / "manifest.json").read_text())["components"]
    geo = {k: (vcomp[k].get("geometry"), vcomp[k].get("placement")) == (pman["components"][k].get("geometry"), pman["components"][k].get("placement"))
           for k in vcomp if k in pman["components"]}
    ck["geometry_preview_vs_passes"] = geo
    if not all(geo.values()) or set(vcomp) != set(pman["components"]):
        fail("preview and passes builds differ in geometry or placement")
    for w, srcs in sorted(tg.items()):
        if "ss" not in srcs:
            continue
        nat = np.load(passes_dir / f"{srcs['native'][0]}.npz")["role"]
        s = np.load(passes_dir / f"{srcs['ss'][0]}.npz")
        _, ss_role, _ = finish.reduce(np.zeros(s["role"].shape + (3,), np.uint8), s["role"], s["accent"], srcs["ss"][1], rs=rs)
        agree = float((nat == ss_role).mean())
        ck[f"role_agreement/{w}"] = round(agree, 4)
        if agree < exp["checks"]["role_agreement_min"]:
            fail(f"{w}: native and supersampled role masks agree on only {agree:.3f}")

    # palette locality: the grade touches only its hue window and the framing-pine role
    presets = frec["presets"]
    for pname, pr in presets.items():
        g = pr.get("grade")
        if not g:
            continue
        for w, srcs in sorted(tg.items()):
            img, role, acc = finish.load(passes_dir, srcs["ss"][0])
            img, role, acc = finish.reduce(img, rs.fold(role), acc, srcs["ss"][1], rs=rs, **pr.get("reduce", {}))
            out_ = finish.grade(img, role, g, rs)
            changed = (out_ != img).any(-1)
            lab = finish.oklab(img.astype(float) / 255)
            h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
            soft = g.get("hue_soft", 15.0)
            window = (h > g["green_hue"][0] - soft) & (h < g["green_hue"][1] + soft)
            stray = changed & ~window & ~np.isin(role, rs.group("near"))
            by_role = {int(r): int(changed[role == r].sum()) for r in np.unique(role)}
            ck[f"palette_locality/{pname}/{w}"] = {"changed_px_by_role": by_role, "changed_outside_window": int(stray.sum())}
            if stray.any():
                fail(f"{pname} {w}: grade changed {int(stray.sum())} pixels outside its hue window")
        break   # the presets share one grade: the first graded preset stands for all (its name is in the report)

    rep["finished_utc"] = infra.utc_now()
    rep["builds"] = {"passes": pb.name, "finish": fb.name, "approved_preview": vb.name}
    rep["status"] = "pass" if not rep["failures"] else "fail"
    infra.write_json(out / "report.json", rep)
    print(json.dumps({"status": rep["status"], "failures": rep["failures"], "report": str(out / "report.json")}, indent=2))
    return 0 if rep["status"] == "pass" else 1

