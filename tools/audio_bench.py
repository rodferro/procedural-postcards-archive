"""Audio-thread load of the live page: compare builds, or find which mixer bus costs the most.

live (default): each build plays the scene in its own headless Chromium (phone viewport) with Sound on, side by side;
  Chrome traces give the nodes processed per render quantum, AudioParam automation events per second, and the audio
  thread's CPU time as a share of real time (median of --windows windows, the builds measured in turn). CPU
  throttling doesn't reach the audio thread, and host speed drifts, so compare builds in one run, not across runs.
buses: renders the live graph (live code paths, voice pools included) offline, once with every bus and once with each
  --off group of buses disconnected; a bus's cost is the difference, in ms of render per s of audio (the first 6 s
  are skipped: a convolver runs for its whole tail after a graph starts). Noisy: read the minimum of several --reps.

A build is an HTML file, or rev:<git revision> for dist/index.html as committed there; the default is the working
tree's dist/index.html (rebuilt first). Probe copies (with debug hooks added) go to a temporary folder.

examples:
  python3 audio_bench.py rev:HEAD dist                      # committed build against the working tree
  python3 audio_bench.py rev:HEAD dist --scene seed1187-japan-winter --wx clear
  python3 audio_bench.py --mode buses --off "water;rain;blossoms;bell;birds,frogs,insects"
"""
import argparse, asyncio, collections, statistics, subprocess, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
from scene import LAUNCH_ARGS, ROOT

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("builds", nargs="*", default=["dist"], help="HTML files, rev:<revision>, or dist (the default)")
ap.add_argument("--mode", choices=["live", "buses"], default="live")
ap.add_argument("--scene", default="seed1187-japan", help="URL hash (default seed1187-japan)")
ap.add_argument("--wx", default="rain", help="weather state for __wx (default rain)")
ap.add_argument("--tod", type=float, default=.45, help="time of day (default .45, midday)")
ap.add_argument("--windows", type=int, default=6, help="live: trace windows per build (default 6)")
ap.add_argument("--off", default="water", help="buses: ;-separated groups of comma-separated buses to disconnect")
ap.add_argument("--reps", type=int, default=3, help="buses: timed runs per configuration (default 3)")
ap.add_argument("--secs", type=float, default=26, help="buses: seconds rendered per run (default 26)")
args = ap.parse_args()

TMP = Path(tempfile.mkdtemp())
HOOKS = "window.__M=()=>M;window.__AC=()=>AC;"
# buses mode: render the live graph offline, ticking every 0.1 s like the export but through the live code paths
BENCH = r"""window.__bench=async(secs,off,sr)=>{
  VIDEO=true;rand=prng(11);B.setRandom(prng(12));
  const oc=new OfflineAudioContext(2,Math.ceil(sr*secs),sr);
  M={};initAudio(oc);soundOn=true;aAcc=0;window.__benchOn=1;
  for(const k of off)M.bus[k].disconnect();
  let tk=0,tS=0;const ST=.1,W=6;
  const sched=t=>{oc.suspend(t).then(()=>{const a=performance.now();if(t===W){tS=a;tk=0;}sceneT=t;
    audioTick(ST,.6+.3*Math.sin(t*.3));tk+=performance.now()-a;if(t+ST<secs-.2)sched(+(t+ST).toFixed(3));oc.resume();});};
  sched(0);
  await oc.startRendering();return {tot:performance.now()-tS,tk};
};"""


def probe(build, i):
    """a probe copy of a build, with the debug hooks; returns (label, path)"""
    if build == "dist":
        subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
        src, label = (ROOT / "dist" / "index.html").read_text(), "dist"
    elif build.startswith("rev:"):
        src = subprocess.run(["git", "-C", str(ROOT), "show", f"{build[4:]}:dist/index.html"],
                             check=True, capture_output=True, text=True).stdout
        label = build
    else:
        src, label = Path(build).read_text(), Path(build).name
    for a in ("window.__audioState=", "(AC.state!=='running'&&!OFF)"):
        if a not in src:
            sys.exit(f"{label}: can't find {a!r} to hook into")
    src = src.replace("window.__audioState=", HOOKS + BENCH + "window.__audioState=", 1)
    src = src.replace("(AC.state!=='running'&&!OFF)", "(AC.state!=='running'&&!OFF&&!window.__benchOn)", 1)
    path = TMP / f"build{i}.html"
    path.write_text(src)
    return label, path


async def trace(cdp, pg, cats, ms):
    ev, done = [], asyncio.Event()
    h1, h2 = (lambda e: ev.extend(e["value"])), (lambda e: done.set())
    cdp.on("Tracing.dataCollected", h1)
    cdp.on("Tracing.tracingComplete", h2)
    await cdp.send("Tracing.start", {"categories": cats, "transferMode": "ReportEvents"})
    await pg.wait_for_timeout(ms)
    await cdp.send("Tracing.end")
    await done.wait()
    cdp.remove_listener("Tracing.dataCollected", h1)
    cdp.remove_listener("Tracing.tracingComplete", h2)
    return ev


async def open_page(p, path, mobile=True):
    # a browser per build: tracing is browser-wide, so builds sharing one would be measured together
    br = await p.chromium.launch(args=LAUNCH_ARGS + ["--autoplay-policy=no-user-gesture-required"])
    ctx = await (br.new_context(viewport={"width": 360, "height": 780}, device_scale_factor=3, is_mobile=True, has_touch=True)
                 if mobile else br.new_context())
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: print(f"page error: {e}", file=sys.stderr))
    await pg.goto(path.as_uri() + "#" + args.scene)
    await pg.wait_for_timeout(300)
    await pg.evaluate(f"__setTod({args.tod});__wx({args.wx!r})")
    return br, pg


async def live(p, builds):
    pages = []
    for label, path in builds:
        br, pg = await open_page(p, path)
        await pg.evaluate("document.getElementById('sndBtn').click()")
        pages.append((label, br, pg, await pg.context.new_cdp_session(pg)))
    await pages[-1][2].wait_for_timeout(10000)  # past the reverbs' start-up tails and any pre-render
    for label, _, pg, cdp in pages:
        ev = await trace(cdp, pg, "webaudio,disabled-by-default-webaudio.audionode", 2000)
        q = sum(1 for e in ev if e["name"] == "RealtimeAudioDestinationHandler::Render")
        c = collections.Counter(e["args"]["node type"] for e in ev
                                if e["name"] == "AudioHandler::ProcessIfNecessary" and e["ph"] == "X")
        auto = sum(1 for e in ev if e["name"] == "AudioParamHandler::InsertEvent")
        print(f"{label:14s} nodes/quantum {sum(c.values()) / q:5.1f} (biquad {c['BiquadFilterNode'] / q:.1f}, "
              f"osc {c['OscillatorNode'] / q:.1f}, panner {c['StereoPannerNode'] / q:.1f}, gain {c['GainNode'] / q:.1f})"
              f"  automation events/s {auto / 2:.0f}")
    cpu = collections.defaultdict(list)
    for _ in range(args.windows):
        for label, _, pg, cdp in pages:
            r = [e for e in await trace(cdp, pg, "webaudio", 4000)
                 if e["name"] == "RealtimeAudioDestinationHandler::Render" and e["ph"] == "X"]
            span = (r[-1]["ts"] + r[-1]["dur"] - r[0]["ts"]) / 1e6
            cpu[label].append(100 * sum(e["tdur"] for e in r) / 1e6 / span)
    for label, v in cpu.items():
        print(f"{label:14s} audio thread CPU {statistics.median(v):5.2f}% of real time (median; {' '.join('%.2f' % x for x in v)})")
    for _, br, _, _ in pages:
        await br.close()


async def buses(p, builds):
    groups = ["-"] + [g for g in args.off.split(";") if g]
    res = collections.defaultdict(list)
    for rep in range(args.reps):
        for label, path in builds:
            for g in groups:
                off = [k for k in g.split(",") if k and k != "-"]
                br, pg = await open_page(p, path, mobile=False)
                await pg.evaluate("__bench(2,[],48000)")  # warm-up: lets a one-time pre-render finish and be cached
                await pg.wait_for_timeout(7000)
                r = await pg.evaluate(f"__bench({args.secs},{off!r},48000)")
                await br.close()
                res[label, g].append((r["tot"] - r["tk"]) / (args.secs - 6))
    for label, _ in builds:
        base = min(res[label, "-"])
        for g in groups:
            m = min(res[label, g])
            cost = "" if g == "-" else f"  bus cost {base - m:5.2f} ms/s"
            print(f"{label:14s} {'all' if g == '-' else 'without ' + g:32s} {m:6.2f} ms/s (min of {' '.join('%.1f' % x for x in res[label, g])}){cost}")


async def main():
    builds = [probe(b, i) for i, b in enumerate(args.builds)]
    async with async_playwright() as p:
        await (live if args.mode == "live" else buses)(p, builds)

asyncio.run(main())
