# Procedural Postcards

Ambient pixel-art landscapes generated entirely by code: no image assets, no audio samples, no AI. The first scene is a mountain lake with a winter-cabin season. Videos rendered from it are published on the YouTube channel **Worlds Made of Math** (@WorldsMadeOfMath) as the "Procedural Postcards" series.

## Layout

- `dist/index.html`: the whole app in one self-contained file, built from `src/` by `tools/build.py` (commit it; the pre-commit hook in `tools/hooks/` runs `build.py --check`, enable it with `git config core.hooksPath tools/hooks`). No runtime dependencies; one self-contained built file: no network requests, not even web fonts (the Silkscreen title font in `src/assets/` is inlined as base64 woff2, the rest of the UI uses `system-ui`), and it works offline.
  - `src/index.html` is the template (`{{src/...}}` includes a file, `{{b64:src/...}}` inlines one as base64); `src/style.css`, `src/shader.glsl` (the fragment shader) and `src/main.js` (everything else) are the sources. Edit those and run `python3 tools/build.py` (or `--watch`).
- `tools/render_segment.py`: renders a frame range to an MP4 segment (Playwright drives headless Chromium, raw RGB frames are piped to ffmpeg).
- `tools/render_audio.py`: renders the soundtrack offline to `audio.wav`.
- `tools/scene.py`: the options both scripts share (`--name`, `--seed`, `--duration`, `--season`, `--plan`, ...), the page setup, which aborts on page errors, and the render folder.
- `renders/<name>/` (gitignored): where both scripts write segments, `audio.wav`, logs and the concat `list.txt` by default. `scene.txt` there records the scene options and refuses a run with different ones.
- `requirements.txt`: Python dependencies for the tools (Playwright only).

## Running

- Build (`python3 tools/build.py`), then open `dist/index.html` directly, or serve it with `python3 -m http.server` and open `http://localhost:8000`.
- URL hash: `#seed1187` picks the world; `#seed1187-autumn` / `#seed1187-winter` start in that season, and editing the hash in the address bar switches world live. Only plain `#name` hashes (letters, digits, hyphens) are used, because the page is also hosted where query strings aren't available.
- There are no automated tests. Verify visual changes by rendering screenshots with Playwright at several times of day and weather states (see "Debug hooks"), at 16:9 desktop **and** a portrait phone viewport (for example 360×780 at DPR 3).

## Python environment

Use the project venv for anything in `tools/`:

```sh
brew install python   # once
"$(brew --prefix)/bin/python3" -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

`ffmpeg` comes from Homebrew (`brew install ffmpeg`), not pip.

## Architecture notes

### Rendering
- The canvas renders at roughly 62k pixels whatever the screen size, then CSS scales it up with `image-rendering: pixelated` by a whole number of device pixels (the canvas is anchored bottom-left and overhangs the window by under one canvas pixel, so the dither grid stays even). Video exports render at exactly 320×180 and ffmpeg scales 8× with `flags=neighbor` to 2560×1440. YouTube gives 1440p uploads its better codec, which keeps the dithering crisp.
- The pixel-art look comes from per-channel quantization (13 levels) with 4×4 Bayer ordered dithering, applied at the end of `main()`.
- Coordinates: `q = gl_FragCoord.xy / H`, so y runs 0..1 and x runs 0..aspect. Horizon `hy` is 0.36 (0.42 in portrait). Layout must work from portrait phones (aspect ≈ 0.46) to wide screens; foreground pine and cabin sizes scale with `fs = clamp(aspect/1.6, .5, 1.)`.
- `world(q, refl)` draws everything above the waterline. Lake pixels call it at the mirrored position instead (once per pixel either way), so anything that should not be reflected (birds) checks `!refl`. The foreground (shore, cabin, smoke, framing pines, rain, snow, fireflies) is drawn in `main()` after the water.
- Keep per-pixel work behind cheap tests: `world()` draws terrain first and only computes `sky()` where it shows, cloud layers skip pixels outside their band, the shoreline pines skip rows above the tallest tree, and the chimney smoke only runs inside the plume's bounding box. These early-outs are exact (output is pixel-identical).
- The live loop draws at 30 fps (like the video export), and at 60 fps during summer rain and lightning, because rain streaks move about 9 canvas pixels per frame at 30 fps and strobe.

### Uniforms
`uTime` (seconds, wrapped at `TP`), `uTod` (time of day 0..1, where 0.25 is sunrise and 0.75 sunset), `uSeed`, `uWind`, `uMoon` (phase), `uCov` / `uRain` / `uDark` (cloud cover, precipitation, darkness from weather), `uFlash` (lightning), `uSeason` (0 summer, 1 autumn, 2 winter; the shader tests the `WIN` / `AUT` booleans set at the top of `main()`), `uDrift` (integrated wind, wrapped at `DP`), `uCO[10]` (cloud drift per layer and fbm octave, wrapped mod 289), `uPan` / `uSpan` (export-only framing, see Video export), `uGeese` (autumn flock: progress across the screen, height above the horizon, direction, number of birds; 0 = none).

### Hard-won lessons (keep these)
- **Keep noise inputs small.** The seed only shifts noise by a small offset (`SO`, under 40 units), and lattice hashes wrap with `mod(i, 289.)` / `mod(i, 512.)`. Large inputs lose float precision on some phone GPUs and break the noise into hard-edged rectangular blocks (seen on an Android phone).
- **Seeds repeat every 997.** The shader sees the seed only through `seedU() = (seed % 997) * .731`, so seeds 997 apart (190, 1187, 2184) draw identical frames; New postcard picks from 1000–9999. The export's lightning schedule and audio `prng` use the full seed, so those still differ. Don't change the formula: it would change every existing world, including seed 1187 (Episodes #1 and #2).
- **That includes time and drift.** Both grow forever in an ambient page left open for hours, so JS sends them wrapped (`t % TP`, `drift % DP`, both 5780) and the shader never multiplies them raw. Write `cyc(k, per)` instead of `uTime*k` (and `dcyc` for `uDrift*k`): it returns the product modulo `per`, with `k` nudged so the wrap is seamless. Use `per = TAU` inside `sin()`, `1.` inside `fract()`, and `289.` for `n2` coordinates or hashed cells (wrap the cell with `mod(ci, 289.)` before hashing). Clouds use `fbm2`, which does not repeat, so JS passes each octave's drift offset already wrapped in `uCO`. Changing `TP`/`DP` means changing them in both places.
- **Never write `uTime * uWind`.** Wind changes over time, so the time×wind product makes drift speed swing and even reverse after a few minutes. Anything that drifts with the wind (clouds, water, snow) uses `uDrift`, which JS accumulates as `drift += wind * dt`.
- **Mountain shading is diagonal.** Lit vs shadow is decided by casting toward the light (`farH(q.x + lightSide*.035) < q.y + .022`). Per-column slope tests produced vertical stripes, especially in portrait.
- **Shading crossfades, it never flips.** The light switches between sun and moon (which sit on opposite sides) and passes overhead at noon and midnight. `lightK` fades to 0 at those moments and shaded surfaces use `litF(lit)` (`mix(shadow, lit, litF(...))`), so both sides meet at a mid tone. A hard `sign()` made every mountain and pine swap its lit side in one frame.
- **Cloud band edges are roughened with `fbm1`.** A fixed height cutoff (or smooth `n1`) made ruler-straight or sine-wave edges.

### Seasons
`SEASONS` in the main script holds everything that differs by season (label, weather names, snow or rain, frozen lake, lightning, wind pitch and boost, water, songbirds, crickets, cabin fire), and `S` is the current entry. Add a season-dependent behavior there rather than as a new boolean. `opts.winter` in `__video` still works and is what `--winter` sends, so summer and winter exports keep their old call string.

Autumn notes: the leaves reuse the snow layers' wrapped fall/drift offsets; their density comes from the gusts (`uWind`), weighted toward the bottom of the frame, and drops in rain. The dawn mist is computed in the shader from `uTod`, `uRain` and `uWind` and drawn after the water (not reflected). Geese are scheduled in JS so audio can follow the same flock: the live page picks its own crossings (daylight, no rain, every few minutes; none with reduced motion), while an export crosses only at `opts.geese` times, with each flock's height, direction and size drawn from a PRNG seeded by the world seed. `geeseAt(flock, t)` gives the uniform for both.

### Weather
`WX` holds the targets for each state (`clear`, `cloudy`, `rain`, `storm`, plus `flurries` for scripted renders). `NEXT` holds the auto-mode transition odds. Current values ease toward the targets with a 7 s time constant and snap once within 0.001, so `uRain` returns to exactly 0. `easeTo`, `windAt` and `seedU` are shared by the live loop and the video export; change them there, not in a copy. In winter, rain is drawn as snowfall (three drifting depth layers), storm becomes a blizzard, and lightning is disabled.

### Audio (Web Audio, all synthesized)
- Every element has its own bus (`M.bus.wind`, `water`, `rain`, `thunder`, `birds`, `insects`, `fire`, `leaves`) feeding `M.master`, and then a compressor. Birds and insects additionally pass through `M.life` (7 kHz lowpass plus a short generated-reverb send). New sounds must go to a bus so the **Sound mixer** sliders (0–200%, saved in localStorage as `pp-mix`) control them.
- In a winter storm, `storm` (0 up to steady snow, 1 in a full blizzard) raises the wind bands' level and pitch with deterministic gusts and opens a soft 1.3–2.5 kHz gust band (`M.gust`), so a blizzard sits ~4.5 LU above snow. The gusts use no `rand()` and the new loops start at fixed offsets, so adding sounds this way leaves the seeded stream, and every other section of an export, unchanged. Single-pass `loudnorm` (dynamic mode) flattens that difference again in a final mix; a two-pass linear `loudnorm` keeps it.
- Autumn (`S.autumnLife`, in `autumnTick`): leaf rustle on the `leaves` bus (a high noise bed plus skitter grains, both following the gusts, quieter in rain); goose honks on `birds` while `geeseNear(sceneT)` returns a flock (6 s before it enters to 6 s after it leaves, panned with it); an owl phrase every 20–60 s at night, answered 40% of the time by a quieter, more distant owl. Crickets use `S.cold`: an evening-to-dawn temperature curve and Dolbear's law stretch the chirp period (about a third of the summer rate), and only `S.cricketN` of the 7 sing. `sceneT` is the scene time audio sees (live seconds since load, or the export's time).
- To add a sound without changing summer or winter exports, create its nodes without `rand()` (fixed loop offsets, like `M.gust` and `M.leafBed`) and only call `rand()` from code that runs in the new season.
- `audioTick` runs at 10 Hz and schedules one-shot events (chirps, crickets, rain ticks, fire crackles) slightly ahead using `AC.currentTime`.
- The user tuned these by ear, so check before changing them: winter wind is pitched slightly *higher* than summer (×1.15; a lower pitch read as a rumble), the fire is a soft ~900 Hz breathing hiss plus louder crackles (a low brown-noise roar also read as rumble), and crickets use Hann-windowed pulses with a slight pitch drop.
- Audio needs a user gesture (the Sound button). The context suspends when the tab is hidden, and about 2 s after Sound is turned off (after the fade); `audioTick` schedules nothing while Sound is off.

### Video export
- `window.__video(seconds, {season, plan, pan, worldAspect, todStart, todSpan})` switches the page into a deterministic mode. It stops the live loop, precomputes a scripted day at 10 Hz (time of day from `todStart`, default 0.19, through `todSpan` of a cycle, default one full day, weather eased per `plan`, seeded lightning), and returns `{ frames(a, b, fps, w, h), audio(sr), pcmChunk(i, size), still(t, w, h), bolts, A }` (`A` holds the precomputed per-0.1 s arrays). The day starts settled in the plan's first state. It is one-way: once `audio()` runs, the live audio graph is replaced, so reload to get the normal page back.
- `audio()` renders the soundtrack in an `OfflineAudioContext`, driving `audioTick` through `suspend()` and `resume()` every 0.1 s so it stays in sync with the frames. Thunder is scheduled relative to its bolt's exact time.
- Everything random in an export is seeded from the world seed: the lightning schedule, and all audio randomness, which goes through `rand()` (`Math.random` live, a `prng` in `audio()`). Never call `Math.random()` in audio code. Two audio renders with the same options match to within 1 LSB on a few dozen samples (float rounding inside Chromium).
- Framing for Shorts (export only, both 0 live): `pan` → `uPan` shifts everything `world()` draws (and the sun/moon, whose positions `sunP`/`moonP` are in world coordinates) by that many screen heights; birds stay in screen space. `worldAspect` → `uSpan` is the width the sun and moon cross, so a portrait window into the 16:9 world keeps the episode's sky and light side. Anything new drawn in `world()` pans automatically; screen-space code in `main()` that compares against `sunP`/`moonP` must add `uPan` to `q.x`. pan=0 is pixel-identical to rendering without it.
- The scripts take `--seed`, `--duration`, `--season` (`--winter` is short for `--season winter`), `--plan`, `--tod-start` and `--tod-span` (see the README; time of day runs from `todStart` over `todSpan` of a day, defaults 0.19 and 1), and `render_segment.py` also takes `--size`, `--scale`, `--pan` and `--world-aspect`; the defaults reproduce the summer episode setup. Renders made before lightning was seeded per world (December 2026) used one lightning schedule for every seed, so Episode #1 cannot be reproduced exactly. Exports made before the blizzard sound change (after tag `ep02-long`) have a quieter winter storm; check out an episode's tag to reproduce its audio.
- Final mux: concat the segments and add the audio with 3 s / 4 s fades (exact commands in the README). Episodes use two-pass `loudnorm` in linear mode (`I=-22:LRA=11:TP=-2`, one constant gain, so the blizzard stays above snow). Extended (sleep) editions use single-pass `loudnorm=I=-22:LRA=8:TP=-2`, which is dynamic and evens out the level. Episodes #1 and #2 and the Short were muxed single-pass.
- Episode #1 used seed 1187, 10 minutes, 30 fps, and this chapter timing: 0:00 pre-dawn, 0:36 sunrise, 1:48 clouds, 2:42 rain, 3:18 storm, 3:54 storm passes, 5:00 clearing, 5:36 sunset, 6:18 night.

### Debug hooks
`window.__wx(state)` snaps the weather (it also accepts `flurries` and `auto`), `window.__setTod(x)` sets the time of day, `window.__rms()` reads the output level after Sound is on, `window.__audioState()` returns the AudioContext state, and `window.__bolt()` triggers thunder, `window.__geese()` starts an autumn geese crossing, and `window.__wind(v)` pins the wind (`__wind()` releases it), e.g. for a windy screenshot. Headless Chromium advances the audio clock normally. If `__rms()` stays 0, the Playwright browser is probably stuck or blocked (e.g. a leftover instance or a pending macOS prompt): close stray browsers and retry.

## Conventions

- Commit as Rodrigo Ferro with the GitHub noreply email `2635396+rodferro@users.noreply.github.com`.
- Keep the README feature list in sync when adding features.
- Respect `prefers-reduced-motion` (followed live if the setting changes): no lightning flashes, steady wind, and time stays frozen unless the user scrubs it or turns on Real clock.
- The repo is private for now. GitHub Pages gets turned on when it goes public.
