"""Render the soundtrack of the scripted day offline to a 44.1 kHz stereo WAV.

example: python3 render_audio.py --seed 1187 --winter --plan '[[0,"flurries"],[0.4,"rain"]]'
"""
import argparse, asyncio, base64, time, wave
from playwright.async_api import async_playwright
from scene import add_scene_args, open_scene, check

SR = 44100

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--out", default="audio.wav", help="output WAV (default: audio.wav)")
add_scene_args(ap)
args = ap.parse_args()


async def main():
    async with async_playwright() as p:
        br, pg, errors = await open_scene(p, args)
        t0 = time.time()
        info = await pg.evaluate(f"V.audio({SR})")
        check(errors)
        print(info, f"{time.time() - t0:.1f}s")
        size = 8 * 1024 * 1024; n = (info["bytes"] + size - 1) // size
        with wave.open(args.out, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
            for i in range(n):
                w.writeframes(base64.b64decode(await pg.evaluate(f"V.pcmChunk({i},{size})")))
        check(errors)
        await br.close()

asyncio.run(main())
