"""Render frames [start, end) of the scripted day to an MP4 segment (30 fps; by default 320x180 scaled 8x to 2560x1440).

example: python3 render_segment.py 0 9000 seg0.mp4 --seed 1187 --winter --plan '[[0,"flurries"],[0.4,"rain"]]'
portrait (Shorts): python3 render_segment.py 9900 11100 short.mp4 --size 180x320 --scale 6 ...   (1080x1920)
"""
import argparse, asyncio, base64, subprocess, sys, time
from playwright.async_api import async_playwright
from scene import add_scene_args, open_scene, check

FPS = 30


def size_arg(text):
    try:
        w, h = (int(v) for v in text.lower().split("x"))
        if w > 0 and h > 0:
            return w, h
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected WIDTHxHEIGHT, e.g. 320x180")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("start", type=int, help="first frame")
ap.add_argument("end", type=int, help="frame to stop before")
ap.add_argument("out", help="output .mp4")
ap.add_argument("--size", type=size_arg, default=(320, 180), help="canvas size in scene pixels (default: 320x180; portrait aspect gets the portrait layout)")
ap.add_argument("--scale", type=int, default=8, help="nearest-neighbor upscale factor (default: 8, giving 2560x1440)")
add_scene_args(ap)
args = ap.parse_args()
W, H = args.size
SC = args.scale
if SC < 1 or (W * SC) % 2 or (H * SC) % 2:
    ap.error("--scale must be at least 1 and give an even output width and height (needed for yuv420p)")
if not 0 <= args.start < args.end <= round(args.duration * FPS):
    ap.error(f"need 0 <= start < end <= {round(args.duration * FPS)} (duration × {FPS} fps)")


async def main():
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-vf", f"scale={W*SC}:{H*SC}:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-g", "60", "-threads", "1", args.out], stdin=subprocess.PIPE)
    t0 = time.time()
    try:
        async with async_playwright() as p:
            br, pg, errors = await open_scene(p, args, (W, H))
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
    print(f"{args.end - args.start} frames ({W}x{H} -> {W*SC}x{H*SC}) in {time.time() - t0:.1f}s")

asyncio.run(main())
