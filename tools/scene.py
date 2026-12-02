"""Shared scene options and page setup for render_segment.py and render_audio.py."""
import argparse, json, sys
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "index.html").as_uri()
STATES = ("clear", "cloudy", "rain", "storm", "flurries")
# SwiftShader renders the same pixels on every machine, so segments rendered separately join cleanly.
LAUNCH_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]


def plan_arg(text):
    try:
        plan = json.loads(text)
        ok = isinstance(plan, list) and plan and all(
            isinstance(s, list) and len(s) == 2 and isinstance(s[0], (int, float)) and 0 <= s[0] <= 1 and s[1] in STATES
            for s in plan)
    except json.JSONDecodeError:
        ok = False
    if not ok:
        raise argparse.ArgumentTypeError(
            f'expected JSON like \'[[0,"clear"],[0.3,"rain"]]\': [fraction 0..1, state] steps, states: {", ".join(STATES)}')
    return plan


def add_scene_args(ap):
    g = ap.add_argument_group("scene (use the same values for every segment and the audio)")
    g.add_argument("--seed", type=int, default=1187, help="world seed (default: 1187)")
    g.add_argument("--duration", type=float, default=600, help="length of the scripted day in seconds (default: 600)")
    g.add_argument("--winter", action="store_true", help="render the winter cabin")
    g.add_argument("--plan", type=plan_arg, help="weather steps as JSON (default: the page's summer storm day)")


def video_call(args):
    opts = {"winter": args.winter}
    if args.plan:
        opts["plan"] = args.plan
    return f"window.__video({args.duration},{json.dumps(opts)})"


async def open_scene(p, args):
    """Launch Chromium, load the page in video mode as window.V. Returns (browser, page, errors)."""
    br = await p.chromium.launch(args=LAUNCH_ARGS)
    pg = await br.new_page(viewport={"width": 320, "height": 180})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    await pg.goto(PAGE + f"#seed{args.seed}")
    await pg.wait_for_timeout(400)
    msg = await pg.evaluate("(()=>{const e=document.getElementById('err');return getComputedStyle(e).display!=='none'?e.textContent:''})()")
    if msg:
        errors.append(msg)
    check(errors)
    await pg.evaluate(f"document.getElementById('ui').style.display='none';window.V={video_call(args)}")
    return br, pg, errors


def check(errors):
    if errors:
        sys.exit("page error: " + "; ".join(errors))
