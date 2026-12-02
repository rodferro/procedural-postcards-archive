# Procedural Postcards

An ambient, endlessly changing pixel-art landscape — an animated postcard from a place that doesn't exist. No gameplay, no image assets: the whole scene is one WebGL2 fragment shader in `index.html`.

## Run

Open `index.html` in a browser (or `python3 -m http.server` and visit localhost:8000). Add `#seed1234` to the URL to pick a scene. The page is self-contained and works offline.

## What's in it

- Ridged-noise mountains with snow caps and sun-facing shading; fbm hills
- Two rows of procedural tiered pines plus framing foreground pines, swaying with a varying wind
- Two drifting cloud layers
- Lake with distorted reflections, ripple highlights and a sun/moon glitter path
- Day/night cycle (adjustable day length, or synced to the real clock), stars, moon phases, birds, fireflies
- Weather state machine (clear → cloudy → rain → storm) with overcast sky, rain streaks, lake ripples and lightning
- Winter season (`#seed1234-winter` or the Season menu): snow-laden pines, snowy hills and banks, a partly frozen lake, snowfall and blizzards instead of rain and storms, and a log cabin whose window glows at dusk with smoke drifting from the chimney
- Pixel-art look: low-res render (~62k pixels), per-channel quantization with 4×4 Bayer dithering
- Respects reduced motion: time stays still unless you scrub it, no lightning flashes

- Procedural nature audio (Web Audio, no samples; press **Sound**): wind bands that follow the gusts, lake lapping, rain hiss plus drop ticks, thunder after lightning (near or far), a dawn bird chorus from four synthesized call types, night crickets, the odd fish plop; in winter, a lighter, higher wind that rises in blizzards and a crackling fire by the cabin (soft breathing hiss, crackles and pops). A **Sound mixer** sets each element's level (0–200%) and remembers it in your browser

## Export a video

`index.html` exposes `window.__video(seconds)`, a deterministic version of the scene: one scripted day (night → dawn → clouds → rain → storm → sunset → night) with lightning and sound seeded from the world seed, rendered frame by frame plus offline audio.

Requirements: `ffmpeg` (`brew install ffmpeg`) and a venv on Homebrew's Python with Playwright:

```sh
brew install python   # once
"$(brew --prefix)/bin/python3" -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Then, with the venv active:

```sh
cd tools
# video, 30 fps, 320×180 upscaled 8× to 2560×1440 (split into frame ranges to render in parallel)
python3 render_segment.py 0 9000 seg0.mp4
python3 render_segment.py 9000 18000 seg1.mp4
# audio (44.1 kHz stereo WAV)
python3 render_audio.py
# join and mux (the fade-out starts 4 s before the end: st = duration - 4)
printf "file 'seg0.mp4'\nfile 'seg1.mp4'\n" > list.txt
ffmpeg -f concat -safe 0 -i list.txt -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=8:TP=-2,afade=t=in:d=3,afade=t=out:st=596:d=4" -ar 48000 -movflags +faststart -shortest out.mp4
```

Both scripts take the same scene options, which must match across every segment and the audio: `--seed` (default 1187), `--duration` in seconds (default 600; frames run up to duration × 30), `--winter` for the winter cabin, and `--plan` with the weather as JSON `[fraction, state]` steps (`clear`, `cloudy`, `rain`, `storm`, `flurries`). For example:

```sh
SCENE=(--seed 1187 --winter --plan '[[0,"clear"],[0.2,"flurries"],[0.35,"storm"],[0.5,"cloudy"],[0.6,"clear"]]')
python3 render_segment.py 0 9000 seg0.mp4 "${SCENE[@]}"
python3 render_audio.py "${SCENE[@]}"
```

The scripts stop with an error if the page throws or ffmpeg fails. `render_audio.py --out` picks the WAV name.

### Portrait Shorts

`render_segment.py --size WxH --scale N` sets the canvas and the nearest-neighbor upscale (default `320x180` × 8). A portrait canvas gets the page's portrait layout, which on its own shows only the left part of the world. `--pan X` slides the distant scenery (mountains, hills, shoreline pines, clouds, stars, sun, moon, glitter path, and their reflections) left by X screen heights, and `--world-aspect 1.7778` makes the sun and moon follow the 16:9 episode's path, so the window shows the same sky and lighting as the episode. The foreground (cabin, smoke, framing pines, snow) stays put. Both default to 0, which renders exactly as before.

The Short for Procedural Postcards #2 (5:30–6:10 of the episode, 1080×1920, 30 fps; the peak sits at world x ≈ 0.739, centered by `--pan 0.46`) was made with, from `tools/`:

```sh
SCENE=(--seed 1187 --duration 600 --winter --plan '[[0,"clear"],[0.16,"cloudy"],[0.24,"rain"],[0.30,"storm"],[0.36,"rain"],[0.42,"cloudy"],[0.48,"clear"],[0.72,"flurries"]]')
python3 render_segment.py 9900 11100 short.mp4 "${SCENE[@]}" --size 180x320 --scale 6 --pan 0.46 --world-aspect 1.7778
python3 render_audio.py "${SCENE[@]}"   # the full day's audio, the same as the episode's
ffmpeg -i short.mp4 -ss 330 -t 40 -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=8:TP=-2,afade=t=in:d=1,afade=t=out:st=38.5:d=1.5" -ar 48000 -movflags +faststart -shortest procedural-postcards-02-short.mp4
```

## Ideas for later

- Slow sustained chords whose key/mode follows time of day
- More seasons (autumn, spring) and other biomes
