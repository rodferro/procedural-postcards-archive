import asyncio, base64, wave, time
from pathlib import Path
PAGE=(Path(__file__).resolve().parent.parent/"index.html").as_uri()
SEED=1187
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        pg = await br.new_page(viewport={"width":320,"height":180})
        errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(PAGE+f"#seed{SEED}")
        await pg.wait_for_timeout(400)
        t0=time.time()
        info=await pg.evaluate("window.V=window.__video(600); V.audio(44100)")
        print(info, f"{time.time()-t0:.1f}s", errs)
        size=8*1024*1024; n=(info['bytes']+size-1)//size
        with wave.open("audio.wav","wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
            for i in range(n): w.writeframes(base64.b64decode(await pg.evaluate(f"V.pcmChunk({i},{size})")))
        await br.close()
asyncio.run(main())
