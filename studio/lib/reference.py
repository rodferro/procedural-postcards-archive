"""Capture the WebGL reference frame from the built page (../dist/index.html), read-only.

The reference is an export frame: window.__video() in deterministic mode, SwiftShader (same pixels on every machine),
exactly as tools/render_segment.py renders episodes. `verify` re-captures and compares decoded pixels, which also
checks that the WebGL implementation still draws this frame unchanged."""
import asyncio, base64, json
import numpy as np
from PIL import Image
from .infra import ROOT, STUDIO, sha256, write_json, utc_now, git_state

REF_DIR = STUDIO / "scenes/mountain-lake/reference"
PAGE = ROOT / "dist/index.html"
LAUNCH = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
SPEC = {"hash": "#seed1187", "duration": 60, "frame": 0, "fps": 30, "size": [320, 180],
        "opts": {"winter": False, "todStart": 0.30, "plan": [[0, "clear"]], "lighting": True}}


async def _grab(spec):
    from playwright.async_api import async_playwright
    w, h = spec["size"]
    async with async_playwright() as p:
        br = await p.chromium.launch(args=LAUNCH)
        pg = await br.new_page(viewport={"width": w, "height": h})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto(PAGE.as_uri() + spec["hash"])
        await pg.wait_for_timeout(400)
        await pg.evaluate("document.getElementById('ui').style.display='none';"
                          f"window.V=window.__video({spec['duration']},{json.dumps(spec['opts'])})")
        f = spec["frame"]
        b = await pg.evaluate(f"V.frames({f},{f + 1},{spec['fps']},{w},{h})")
        version = br.version
        await br.close()
    if errors:
        raise SystemExit("page error: " + "; ".join(errors))
    return np.frombuffer(base64.b64decode(b), np.uint8).reshape(h, w, 3), version


def capture():
    png = REF_DIR / "webgl-320x180.png"
    if png.exists():
        raise SystemExit(f"{png} exists; use `verify-reference` (the reference is never overwritten)")
    rgb, chromium = asyncio.run(_grab(SPEC))
    REF_DIR.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).save(png)
    Image.fromarray(rgb).resize((1280, 720), Image.NEAREST).save(REF_DIR / "webgl-320x180-x4.png")
    write_json(REF_DIR / "capture.json", {
        "description": "Procedural Postcards mountain lake, summer morning (07:12), clear, seed 1187: the Studio "
                       "Phase 1 artistic benchmark", "page": "dist/index.html", "spec": SPEC,
        "time_of_day": "0.30 of a day = 07:12; 0.25 is sunrise", "renderer": "Chromium (Playwright) + SwiftShader",
        "chromium": chromium, "launch_args": LAUNCH, "git": git_state(), "captured_utc": utc_now(),
        "dist_index_sha256": sha256(PAGE), "png_sha256": sha256(png),
        "pixels_sha256": __import__("hashlib").sha256(rgb.tobytes()).hexdigest()})
    print(f"captured {png}")


def verify():
    ref = np.asarray(Image.open(REF_DIR / "webgl-320x180.png").convert("RGB"))
    rgb, _ = asyncio.run(_grab(SPEC))
    diff = int(np.abs(ref.astype(int) - rgb).max())
    return {"pixel_identical": diff == 0, "max_channel_difference": diff,
            "changed_pixels": int((ref != rgb).any(-1).sum())}
