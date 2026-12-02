# Procedural Postcards

An ambient, endlessly changing pixel-art landscape — an animated postcard from a place that doesn't exist. No gameplay, no image assets: the whole scene is one WebGL2 fragment shader in `index.html`.

## Run

Open `index.html` in a browser (or `python3 -m http.server` and visit localhost:8000). Add `#seed1234` to the URL to pick a scene.

## What's in it

- Ridged-noise mountains with snow caps and sun-facing shading; fbm hills
- Two rows of procedural tiered pines plus framing foreground pines, swaying with a varying wind
- Two drifting cloud layers
- Lake with distorted reflections, ripple highlights and a sun/moon glitter path
- Day/night cycle (adjustable day length, or synced to the real clock), stars, moon phases, birds, fireflies
- Weather state machine (clear → cloudy → rain → storm) with overcast sky, mist, rain streaks, lake ripples and lightning
- Winter season (`#seed1234-winter` or the Season menu): snow-laden pines, snowy hills and banks, a partly frozen lake, snowfall and blizzards instead of rain and storms, and a log cabin whose window glows at dusk with smoke drifting from the chimney
- Pixel-art look: low-res render (~62k pixels), per-channel quantization with 4×4 Bayer dithering

- Procedural nature audio (Web Audio, no samples; press **Sound**): wind bands that follow the gusts, lake lapping, rain hiss plus drop ticks, thunder after lightning (near or far), a dawn bird chorus from four synthesized call types, night crickets, the odd fish plop; in winter, muffled wind and a crackling fire by the cabin (soft breathing hiss, crackles and pops). A **Sound mixer** sets each element's level (0–200%) and remembers it in your browser

## Export a video

`index.html` exposes `window.__video(seconds)`, a deterministic version of the scene: one scripted day (night → dawn → clouds → rain → storm → sunset → night) with seeded lightning, rendered frame by frame plus offline audio.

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
# video, 30 fps, 320×180 upscaled 8× to 2560×1440 (split into chunks to render in parallel)
python3 render_segment.py 0 9000 seg0.mp4
python3 render_segment.py 9000 18000 seg1.mp4
# audio (44.1 kHz stereo WAV)
python3 render_audio.py
# join and mux
printf "file 'seg0.mp4'\nfile 'seg1.mp4'\n" > list.txt
ffmpeg -f concat -safe 0 -i list.txt -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=8:TP=-2,afade=t=in:d=3,afade=t=out:st=596:d=4" -ar 48000 -movflags +faststart -shortest out.mp4
```

Change `SEED` in the scripts to render another world. `window.__video(seconds, {winter: true, plan})` renders the winter cabin; `plan` is a list of `[fraction, state]` weather steps (`clear`, `cloudy`, `rain`, `storm`, `flurries`).

## Ideas for later

- Slow sustained chords whose key/mode follows time of day
- More seasons (autumn, spring) and other biomes
