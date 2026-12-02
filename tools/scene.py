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
    g.add_argument("--tod-start", type=float, default=0.19, help="time of day at the first frame, 0..1 of a day "
                   "(0.25 sunrise, 0.75 sunset; default: 0.19, about 04:34)")
    g.add_argument("--tod-span", type=float, default=1, help="fraction of a day the whole video covers (default: 1)")
    g.add_argument("--pan", type=float, default=0, help="shift the distant scenery, sun and moon left by this many "
                   "screen heights, to frame a different part of the world (default: 0)")
    g.add_argument("--world-aspect", type=float, default=0, help="width/height of the world the sun and moon cross "
                   "(default: the frame's own); use 1.7778 with --pan so a portrait frame shows the 16:9 episode's sky")


def video_call(args):
    opts = {"winter": args.winter}
    if args.plan:
        opts["plan"] = args.plan
    if args.tod_start != 0.19:
        opts["todStart"] = args.tod_start
    if args.tod_span != 1:
        opts["todSpan"] = args.tod_span
    if getattr(args, "pan", 0):
        opts["pan"] = args.pan
    if getattr(args, "world_aspect", 0):
        opts["worldAspect"] = args.world_aspect
    return f"window.__video({args.duration},{json.dumps(opts)})"


async def open_scene(p, args, size=(320, 180)):
    """Launch Chromium, load the page in video mode as window.V. Returns (browser, page, errors).
    The frames' size is passed to V.frames(); the viewport only matches it for tidiness."""
    br = await p.chromium.launch(args=LAUNCH_ARGS)
    pg = await br.new_page(viewport={"width": size[0], "height": size[1]})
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
