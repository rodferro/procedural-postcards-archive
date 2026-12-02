"""Render frames [start, end) of the scripted day to an MP4 segment (30 fps; by default 320x180 scaled 8x to 2560x1440).

By default the segment goes to renders/<name>/seg<start>-<end>.mp4 with a .log beside it, and renders/<name>/list.txt
is rewritten to list every finished segment in order, ready for ffmpeg's concat demuxer.

example: python3 render_segment.py 0 9000 --seed 1187 --winter --plan '[[0,"flurries"],[0.4,"rain"]]'
portrait (Shorts): python3 render_segment.py 9900 11100 --size 180x320 --scale 6 ...   (1080x1920)
"""
import argparse, asyncio, base64, os, re, subprocess, sys, threading, time
from pathlib import Path
from playwright.async_api import async_playwright
from scene import add_scene_args, open_scene, check, render_dir, tee_output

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
ap.add_argument("out", nargs="?", help="output .mp4 (default: renders/<name>/seg<start>-<end>.mp4)")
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

# segments of another size or scale (e.g. a Short of the same scene) get their own suffix and list
SUFFIX = "" if (W, H, SC) == (320, 180, 8) else f"-{W}x{H}x{SC}"
if args.out:
    OUT, LISTED = Path(args.out), False
else:
    OUT, LISTED = render_dir(args) / f"seg{args.start:06d}-{args.end:06d}{SUFFIX}.mp4", True
PART = OUT.with_name(OUT.name + ".part")  # ffmpeg writes here; renamed once the segment is complete
LOG = tee_output(OUT.with_suffix(".log"))
print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} frames {args.start}-{args.end} -> {OUT}")


def write_list(d):
    """Rewrite list.txt (or list<suffix>.txt) in d from the finished segments, warning about gaps and overlaps."""
    segs = []
    for f in d.glob(f"seg*{SUFFIX}.mp4"):
        m = re.fullmatch(rf"seg(\d+)-(\d+){re.escape(SUFFIX)}\.mp4", f.name)
        if m:
            segs.append((int(m[1]), int(m[2]), f.name))
    segs.sort()
    end = 0
    for a, b, name in segs:
        if a != end:
            print(f"warning: list has {'a gap' if a > end else 'an overlap'} at frame {end} ({name})")
        end = max(end, b)
    total = round(args.duration * FPS)
    lst = d / f"list{SUFFIX}.txt"
    tmp = lst.with_name(lst.name + f".{os.getpid()}")
    tmp.write_text("".join(f"file '{n}'\n" for _, _, n in segs))
    os.replace(tmp, lst)
    print(f"{lst}: {len(segs)} segment(s), frames 0-{end} of {total}" + ("" if end == total else " (not complete yet)"))


async def main():
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-vf", f"scale={W*SC}:{H*SC}:flags=neighbor", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-g", "60", "-threads", "1", "-f", "mp4", str(PART)], stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=False)
    # copy ffmpeg's error output to our stderr (and so to the log) without letting its pipe fill up
    err = threading.Thread(target=lambda: [sys.stderr.write(l.decode(errors="replace")) for l in ff.stderr], daemon=True)
    err.start()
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
        ff.wait(); err.join(); PART.unlink(missing_ok=True)
        sys.exit(f"ffmpeg exited early with code {ff.returncode}")
    except BaseException:  # page error, Playwright failure, Ctrl-C: don't leave a half-written file being encoded
        ff.kill(); ff.wait(); PART.unlink(missing_ok=True)
        raise
    ff.stdin.close()
    if ff.wait():
        err.join(); PART.unlink(missing_ok=True)
        sys.exit(f"ffmpeg failed with exit code {ff.returncode}")
    err.join()
    os.replace(PART, OUT)
    print(f"{args.end - args.start} frames ({W}x{H} -> {W*SC}x{H*SC}) in {time.time() - t0:.1f}s")
    if LISTED:
        write_list(OUT.parent)

asyncio.run(main())
