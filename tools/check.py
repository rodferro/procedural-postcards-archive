"""Regression check, step 1: record a build's export frames and soundtracks to a JSON file.

For every biome and season (from tools/biomes.json, with the episodes' scene options where there is one) it hashes
24 export frames across the scripted day at 320x180 and 180x390 with the lighting pass on, 6 frames with it off,
and keeps a 60 s soundtrack (22.05 kHz). Compare two recordings with cmp.py. A season the build doesn't have is
skipped, so a reference from before a season existed still compares the others.

examples:
  python3 check.py ref.json --rev HEAD       # the committed build (dist/index.html at that commit)
  python3 check.py new.json                  # the working tree's dist/index.html (rebuilt first)
  python3 cmp.py ref.json new.json
"""
import argparse, asyncio, base64, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from playwright.async_api import async_playwright
from scene import LAUNCH_ARGS, ROOT

# scene options per season: the episodes' where there is one (Episode #2 winter, #3 spring garden, #4 autumn garden)
OPTS = {
    ('lake', 'autumn'): dict(geese=[100, 300], gusts=[200]),
    ('lake', 'winter'): dict(plan=[[0, 'clear'], [.2, 'flurries'], [.35, 'storm'], [.5, 'cloudy'], [.6, 'clear']]),
    ('japan', 'spring'): dict(plan=[[0, 'clear'], [.17, 'cloudy'], [.26, 'rain'], [.40, 'cloudy'], [.46, 'clear']], gusts=[105, 450]),
    ('japan', 'autumn'): dict(plan=[[0, 'clear'], [.30, 'cloudy'], [.35, 'rain'], [.43, 'cloudy'], [.49, 'clear']], gusts=[130, 305, 450]),
}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("out", help="JSON file to write")
g = ap.add_mutually_exclusive_group()
g.add_argument("--rev", help="record dist/index.html as committed at this git revision (tag, branch, commit)")
g.add_argument("--page", help="record this HTML file")
ap.add_argument("--only", help="comma-separated biome-season names to record (default: all)")
args = ap.parse_args()

if args.rev:
    tmp = Path(tempfile.mkdtemp()) / "index.html"
    tmp.write_bytes(subprocess.run(["git", "-C", str(ROOT), "show", f"{args.rev}:dist/index.html"], check=True, capture_output=True).stdout)
    page = tmp
elif args.page:
    page = Path(args.page).resolve()
else:
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
    page = ROOT / "dist" / "index.html"
manifest = json.loads((ROOT / "tools" / "biomes.json").read_text())["biomes"]
scenes = [(b, s) for b, d in manifest.items() for s in d["seasons"]]
if args.only:
    scenes = [x for x in scenes if f"{x[0]}-{x[1]}" in args.only.split(",")]


async def main():
    res = {}
    async with async_playwright() as p:
        br = await p.chromium.launch(args=LAUNCH_ARGS)
        for biome, season in scenes:
            name, o = f"{biome}-{season}", dict(biome=biome, season=season, **OPTS.get((biome, season), {}))
            for light in (True, False):
                pg = await br.new_page(viewport={"width": 320, "height": 180})
                errors = []
                pg.on("pageerror", lambda e: errors.append(str(e)))
                await pg.goto(page.as_uri() + "#seed1187")
                await pg.wait_for_timeout(300)
                await pg.evaluate(f"window.V=__video(600,{json.dumps({**o, 'lighting': light})})")
                if await pg.evaluate("document.getElementById('season').value") != season or errors:
                    print(f"{name}: not in this build, skipped", *errors)
                    await pg.close()
                    break
                times = [i * 25 + 7 for i in range(24)] if light else [i * 100 + 11 for i in range(6)]
                for t in times:
                    f = t * 30
                    for w, h in ([(320, 180), (180, 390)] if light else [(320, 180)]):
                        b = await pg.evaluate(f"V.frames({f},{f + 1},30,{w},{h})")
                        res[f"{name} L{int(light)} f{f} {w}x{h}"] = hashlib.sha1(b.encode()).hexdigest()[:12]
                if light:
                    await pg.evaluate(f"(async()=>{{await __video(60,{json.dumps(o)}).audio(22050)}})()")
                    chunks, i = [], 0  # 16-bit stereo PCM, read in 1 MiB chunks
                    while True:
                        c = await pg.evaluate(f"(()=>{{const u=window.__pcm.subarray({i}*1048576,({i}+1)*1048576);let s='';for(let k=0;k<u.length;k+=32768)s+=String.fromCharCode.apply(null,u.subarray(k,k+32768));return btoa(s)}})()")
                        if not c: break
                        chunks.append(base64.b64decode(c)); i += 1
                    res[f"{name} audio"] = base64.b64encode(b"".join(chunks)).decode()
                await pg.close()
            print(name, flush=True)
        await br.close()
    Path(args.out).write_text(json.dumps(res))

asyncio.run(main())
