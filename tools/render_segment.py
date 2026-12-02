"""Render frames [start, end) of the scripted day to an MP4 segment (30 fps, 320x180 scaled 8x to 2560x1440).

example: python3 render_segment.py 0 9000 seg0.mp4 --seed 1187 --winter --plan '[[0,"flurries"],[0.4,"rain"]]'
"""
import argparse, asyncio, base64, subprocess, sys, time
from playwright.async_api import async_playwright
from scene import add_scene_args, open_scene, check

FPS, W, H, SC = 30, 320, 180, 8

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("start", type=int, help="first frame")
ap.add_argument("end", type=int, help="frame to stop before")
ap.add_argument("out", help="output .mp4")
add_scene_args(ap)
args = ap.parse_args()
if not 0 <= args.start < args.end <= round(args.duration * FPS):
    ap.error(f"need 0 <= start < end <= {round(args.duration * FPS)} (duration × {FPS} fps)")


async def main():
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-vf", f"scale={W*SC}:{H*SC}:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-g", "60", "-threads", "1", args.out], stdin=subprocess.PIPE)
    t0 = time.time()
    try:
        async with async_playwright() as p:
            br, pg, errors = await open_scene(p, args)
            for k in range(args.start, args.end, 30):
                s = await pg.evaluate(f"V.frames({k},{min(args.end, k + 30)},{FPS},{W},{H})")
                check(errors)
                ff.stdin.write(base64.b64decode(s))
            await br.close()
    except BrokenPipeError:
        sys.exit(f"ffmpeg exited early with code {ff.wait()}")
    except BaseException:  # page error, Playwright failure, Ctrl-C: don't leave a half-written file being encoded
        ff.kill(); ff.wait()
        raise
    ff.stdin.close()
    if ff.wait():
        sys.exit(f"ffmpeg failed with exit code {ff.returncode}")
    print(f"{args.end - args.start} frames in {time.time() - t0:.1f}s")

asyncio.run(main())
