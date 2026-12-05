"""Shared scene options, page setup and render folder for render_segment.py and render_audio.py."""
import argparse, hashlib, json, re, sys
from pathlib import Path
import build

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "dist" / "index.html").as_uri()  # built from src/ by tools/build.py; open_scene rebuilds it first
RENDERS = ROOT / "renders"  # gitignored
STATES = ("clear", "cloudy", "rain", "storm", "flurries")
# Renders always use the current src/: build first (atomic and only on change, so parallel runs are safe). The biomes
# and their seasons come from the manifest build.py generates from the descriptors.
build.write(build.build())
_MANIFEST = json.loads(build.MANIFEST.read_text())
BIOMES = {b: v["seasons"] for b, v in _MANIFEST["biomes"].items()}
SEASON_DEFAULT = {b: v["default"] for b, v in _MANIFEST["biomes"].items()}
DEFAULT_BIOME = _MANIFEST["default"]
SEASONS = tuple(dict.fromkeys(s for ss in BIOMES.values() for s in ss))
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


def times_arg(text):
    try:
        ts = [float(v) for v in text.split(",") if v.strip()]
        if ts and all(t >= 0 for t in ts):
            return ts
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected comma-separated times in seconds, e.g. 95,410")


def name_arg(text):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text):
        raise argparse.ArgumentTypeError("use letters, digits, '.', '_' and '-'")
    return text


def add_scene_args(ap):
    g = ap.add_argument_group("scene (use the same values for every segment and the audio)")
    g.add_argument("--name", type=name_arg, help="render folder renders/NAME for segments, audio, lists and logs "
                   "(default: from the seed, season, duration and a hash of all scene options)")
    g.add_argument("--seed", type=int, default=1187, help="world seed (default: 1187)")
    g.add_argument("--duration", type=float, default=600, help="length of the scripted day in seconds (default: 600)")
    g.add_argument("--biome", choices=BIOMES, default=DEFAULT_BIOME, help=f"the place (default: {DEFAULT_BIOME})")
    g.add_argument("--season", choices=SEASONS, help="the biome's season (default: the biome's own; " + "; ".join(f"{b}: {', '.join(s)}" for b, s in BIOMES.items()) + ")")
    g.add_argument("--winter", action="store_true", help="same as --season winter")
    g.add_argument("--plan", type=plan_arg, help="weather steps as JSON (default: the page's summer storm day)")
    g.add_argument("--tod-start", type=float, default=0.19, help="time of day at the first frame, 0..1 of a day "
                   "(0.25 sunrise, 0.75 sunset; default: 0.19, about 04:34)")
    g.add_argument("--tod-span", type=float, default=1, help="fraction of a day the whole video covers (default: 1)")
    g.add_argument("--geese", type=times_arg, help="autumn: times in seconds when a V of geese starts crossing "
                   "(about 36 s each), comma-separated, e.g. 95,410 (default: none)")
    g.add_argument("--gusts", type=times_arg, help="times in seconds when a strong gust starts (about 18 s each; "
                   "a hanafubuki in the garden), comma-separated, e.g. 105,450 (default: none)")
    g.add_argument("--palette", choices=("fixed", "tod", "fixed-flat", "tod-flat", "raw"), help="experimental: map "
                   "the final colors to a curated palette (src/engine/palettes.js) instead of the per-channel quantize: one "
                   "per biome and season (fixed) or per time of day (tod), dithered or -flat; raw skips quantizing (default: off)")
    g.add_argument("--pan", type=float, default=0, help="shift the distant scenery, sun and moon left by this many "
                   "screen heights, to frame a different part of the world (default: 0)")
    g.add_argument("--world-aspect", type=float, default=0, help="width/height of the world the sun and moon cross "
                   "(default: the frame's own); use 1.7778 with --pan so a portrait frame shows the 16:9 episode's sky")


def season(args):
    if args.winter and args.season not in (None, "winter"):
        sys.exit(f"--winter conflicts with --season {args.season}")
    seasons = BIOMES[args.biome]
    s = args.season or ("winter" if args.winter else SEASON_DEFAULT[args.biome])
    if s not in seasons:
        sys.exit(f"the {args.biome} biome has no {s} season (it has {', '.join(seasons)})")
    return s


def video_call(args):
    # lake summer and winter keep the call string they always had (it names default render folders)
    s = season(args)
    if args.biome != DEFAULT_BIOME:
        opts = {"biome": args.biome, "season": s}
    else:
        opts = {"season": s} if s == "autumn" else {"winter": s == "winter"}
    if args.plan:
        opts["plan"] = args.plan
    if args.tod_start != 0.19:
        opts["todStart"] = args.tod_start
    if args.tod_span != 1:
        opts["todSpan"] = args.tod_span
    if args.geese:
        opts["geese"] = args.geese
    if args.gusts:
        opts["gusts"] = args.gusts
    if args.palette:
        opts["palette"] = args.palette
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


def render_dir(args):
    """renders/<name>/, created on first use. scene.txt records the scene options, so a later run with
    different options can't mix its segments or audio into the same folder."""
    scene = f"#seed{args.seed} {video_call(args)}"
    place = season(args) if args.biome == DEFAULT_BIOME else f"{args.biome}-{season(args)}"
    name = args.name or "seed{}-{}-{:g}s-{}".format(args.seed, place, args.duration,
                                                   hashlib.sha1(scene.encode()).hexdigest()[:6])
    d = RENDERS / name
    d.mkdir(parents=True, exist_ok=True)
    f = d / "scene.txt"
    if f.exists() and f.read_text().strip() != scene:
        sys.exit(f"{d} holds a different scene:\n  {f.read_text().strip()}\nthis run:\n  {scene}\npick another --name")
    f.write_text(scene + "\n")
    return d


class _Tee:
    def __init__(self, stream, file): self.stream, self.file = stream, file
    def write(self, s): self.stream.write(s); self.file.write(s); self.file.flush()
    def flush(self): self.stream.flush(); self.file.flush()


def tee_output(path):
    """Copy this script's stdout and stderr (prints, errors, tracebacks) to a log file."""
    f = open(path, "a")
    sys.stdout, sys.stderr = _Tee(sys.stdout, f), _Tee(sys.stderr, f)
    return f
