"""Render the soundtrack of the scripted day offline to a 44.1 kHz stereo WAV.

By default it goes to renders/<name>/audio.wav, next to the scene's video segments, with audio.log beside it.

example: python3 render_audio.py --seed 1187 --winter --plan '[[0,"flurries"],[0.4,"rain"]]'
"""
import argparse, asyncio, base64, os, time, wave
from pathlib import Path
from playwright.async_api import async_playwright
from scene import add_scene_args, open_scene, check, render_dir, tee_output

SR = 44100

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--out", help="output WAV (default: renders/<name>/audio.wav)")
add_scene_args(ap)
args = ap.parse_args()
OUT = Path(args.out) if args.out else render_dir(args) / "audio.wav"
PART = OUT.with_name(OUT.name + ".part")  # renamed once the WAV is complete
LOG = tee_output(OUT.with_suffix(".log"))
print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} audio -> {OUT}")


async def main():
    async with async_playwright() as p:
        br, pg, errors = await open_scene(p, args)
        t0 = time.time()
        info = await pg.evaluate(f"V.audio({SR})")
        check(errors)
        print(info, f"{time.time() - t0:.1f}s")
        size = 8 * 1024 * 1024; n = (info["bytes"] + size - 1) // size
        with wave.open(str(PART), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            for i in range(n):
                w.writeframes(base64.b64decode(await pg.evaluate(f"V.pcmChunk({i},{size})")))
        check(errors)
        await br.close()
    os.replace(PART, OUT)

asyncio.run(main())
