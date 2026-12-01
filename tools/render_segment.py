import asyncio, sys, subprocess, base64, time
from pathlib import Path
PAGE=(Path(__file__).resolve().parent.parent/"index.html").as_uri()
SEED=1187
from playwright.async_api import async_playwright
a,b,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
FPS,W,H,SC=30,320,180,8
async def main():
    ff=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
        "-vf",f"scale={W*SC}:{H*SC}:flags=neighbor","-c:v","libx264","-preset","veryfast","-crf","16","-pix_fmt","yuv420p",
        "-g","60","-threads","1",out],stdin=subprocess.PIPE)
    async with async_playwright() as p:
        br = await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        pg = await br.new_page(viewport={"width":320,"height":180})
        await pg.goto(PAGE+f"#seed{SEED}")
        await pg.wait_for_timeout(400)
        await pg.evaluate("document.getElementById('ui').style.display='none';window.V=window.__video(600)")
        t0=time.time()
        for k in range(a,b,30):
            s=await pg.evaluate(f"V.frames({k},{min(b,k+30)},{FPS},{W},{H})")
            ff.stdin.write(base64.b64decode(s))
        await br.close()
    ff.stdin.close(); ff.wait()
    print(f"{b-a} frames in {time.time()-t0:.1f}s")
asyncio.run(main())
