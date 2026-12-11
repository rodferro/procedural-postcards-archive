#!/usr/bin/env python3
"""Postcards Studio command line. Run with studio/.venv/bin/python."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("capture-reference", help="capture the WebGL reference frame (once; never overwritten)")
    sub.add_parser("verify-reference", help="re-capture the reference and compare decoded pixels")
    for name, helptext in (("preview", "build the scene and render a cheap preview"),
                           ("pines", "pine variation contact sheets"),
                           ("passes", "render the finishing passes (native and supersampled) from one scene build")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--scene", default="mountain-lake")
        p.add_argument("--build-id")
        p.add_argument("--recipe", help="recipe file (default: scenes/<scene>/recipe.json)")
        p.add_argument("--blender")
        p.add_argument("--allow-blender-mismatch", action="store_true")
        p.add_argument("--set", action="append", default=[], metavar="PATH=JSON",
                       help="override a recipe value, e.g. --set render.samples=64 (recorded)")
    c = sub.add_parser("compare", help="study sheets: reference plus builds at 320/640, diagnostic quantisation, crops")
    c.add_argument("--build", action="append", nargs=2, metavar=("BUILD", "LABEL"), required=True)
    c.add_argument("--out", required=True, help="output folder (created; never overwritten)")
    c.add_argument("--title", default="Mountain lake study")
    c.add_argument("--no-crops", action="store_true")
    c.add_argument("--no-diag", action="store_true", help="no diagnostic-quantisation columns (finished images)")
    fn = sub.add_parser("finish", help="pixel-art finishing from a passes build (presets in scenes/<scene>/finish.json)")
    fn.add_argument("--scene", default="mountain-lake")
    fn.add_argument("--passes", required=True, help="passes build folder name, e.g. passes-1b-p1")
    fn.add_argument("--build-id")
    fn.add_argument("--preset", nargs="*", help="presets to run (default: all)")
    fn.add_argument("--set", action="append", default=[], metavar="PRESET.PATH=JSON")
    ex = sub.add_parser("export", help="export one finished image with an unambiguous name (defaults: finish.json _export)")
    ex.add_argument("--scene", default="mountain-lake")
    ex.add_argument("--finish", required=True, help="finish build folder name, e.g. finish-1b-final")
    ex.add_argument("--preset"); ex.add_argument("--source", choices=["ss", "native"])
    ex.add_argument("--res", type=int); ex.add_argument("--scale", type=int); ex.add_argument("--name")
    v = sub.add_parser("verify", help="reproduce milestone baselines and the approved output; run the 1C checks")
    v.add_argument("--scene", default="mountain-lake")
    v.add_argument("--build-id", required=True)
    v.add_argument("--blender")
    v.add_argument("--allow-blender-mismatch", action="store_true")
    v.add_argument("--skip-baselines", action="store_true", help="only the approved output and checks")
    an = sub.add_parser("anim", help="Phase 3: render animation frames (scenes/<scene>/animation.json)")
    an.add_argument("--scene", default="mountain-lake")
    an.add_argument("--build-id", required=True)
    an.add_argument("--seconds", type=float, default=4.0)
    an.add_argument("--frames", type=int, nargs=2, metavar=("FIRST", "END"), help="render only these frames")
    an.add_argument("--subdir", help="write frames here instead of passes/ (e.g. an isolated re-render)")
    an.add_argument("--rerender", action="store_true")
    an.add_argument("--set", action="append", default=[], metavar="PATH=JSON", help="recipe override (e.g. render.denoise=false)")
    an.add_argument("--anim-set", action="append", default=[], metavar="PATH=JSON", help="animation.json override (e.g. render.samples=4)")
    an.add_argument("--blender"); an.add_argument("--allow-blender-mismatch", action="store_true")
    af = sub.add_parser("anim-finish", help="Phase 3: finish animation frames")
    af.add_argument("--scene", default="mountain-lake")
    af.add_argument("--anim", required=True, help="anim build id")
    af.add_argument("--tag", required=True)
    af.add_argument("--preset")
    af.add_argument("--lock", choices=["frame0"])
    af.add_argument("--warp-follow", action="store_true", help="edge_warp field moves with each cloud layer")
    am = sub.add_parser("anim-metrics", help="Phase 3: stability metrics and review artefacts for finished frames")
    am.add_argument("--scene", default="mountain-lake")
    am.add_argument("--anim", required=True)
    am.add_argument("--tag", required=True)
    a = ap.parse_args()
    if a.cmd == "capture-reference":
        from lib import reference; reference.capture()
    elif a.cmd == "verify-reference":
        from lib import reference; print(json.dumps(reference.verify(), indent=2))
    elif a.cmd == "export":
        from lib import finish; finish.export(a)
    elif a.cmd == "anim":
        from lib import animate; animate.run(a)
    elif a.cmd == "anim-finish":
        from lib import animate; animate.finish_frames(a)
    elif a.cmd == "anim-metrics":
        from lib import motion; motion.run(a)
    elif a.cmd == "verify":
        from lib import verify; sys.exit(verify.run(a))
    elif a.cmd == "finish":
        from lib import finish; finish.run(a)
    elif a.cmd == "compare":
        from lib import compare
        from lib.infra import BUILDS
        out = BUILDS / "mountain-lake" / "reviews" / a.out
        if out.exists():
            raise SystemExit(f"{out} exists")
        out.mkdir(parents=True)
        compare.sheet(a.build, out / "sheet.png", a.title, diag=not a.no_diag)
        if not a.no_crops:
            compare.crops(a.build, out / "crops.png", a.title + ": detail crops", diag=not a.no_diag)
        print(out)
    else:
        from lib import build; build.run(a)


if __name__ == "__main__":
    main()
