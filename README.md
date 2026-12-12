# Procedural Postcards

An ambient, endlessly changing pixel-art landscape — an animated postcard from a place that doesn't exist. No gameplay, no image assets: each scene is drawn by one WebGL2 fragment shader and scored by synthesized Web Audio. A small engine (`src/engine/`: sky, weather, light, audio, video export) runs biomes (`src/biomes/`), places with their own seasons; the first is a mountain lake. `python3 tools/build.py` inlines everything into one self-contained page, `dist/index.html`.

**[Run it in your browser →](https://rodferro.github.io/procedural-postcards-archive/)** (click **Sound** for the audio)

| | Spring | Summer | Autumn | Winter |
|---|---|---|---|---|
| **Mountain lake** | ![Mountain lake in spring, a rainbow after a shower](docs/screenshots/lake-spring.png) | ![Mountain lake in summer, late afternoon](docs/screenshots/lake-summer.png) | ![Mountain lake in autumn, leaves on the wind](docs/screenshots/lake-autumn.png) | ![Mountain lake in winter, the cabin at dusk](docs/screenshots/lake-winter.png) |
| **Japanese garden** | ![Japanese garden in spring, a hanafubuki of cherry petals](docs/screenshots/japan-spring.png) | ![Japanese garden in summer, lotus on the pond](docs/screenshots/japan-summer.png) | ![Japanese garden in autumn, maples and a ginkgo](docs/screenshots/japan-autumn.png) | ![Japanese garden in winter, midday sun on the snow](docs/screenshots/japan-winter.png) |

Episodes made with it are on YouTube at [@seedscapes](https://www.youtube.com/@seedscapes), one for each season. This repository is the finished WebGL version, kept as an archive; Episode #4 (Momiji) was its last.

## Run

Use the [live page](https://rodferro.github.io/procedural-postcards-archive/), or open `dist/index.html` in a browser (or `python3 -m http.server` and visit localhost:8000). Add `#seed1234` to the URL to pick a scene, and a season after it (`#seed1234-winter`). Other biomes add their name (`#seed1234-japan`, in general `#seed1234-<biome>-<season>`), or pick one from the Biome menu. Seeds repeat every 997: `#seed190`, `#seed1187` and `#seed2184` show the same world (New postcard picks from 1000–9999, so each world has about nine seeds), though a video export's lightning schedule and sound details still follow the full seed. The page is self-contained and works offline.

## What's in it

- Ridged-noise mountains with snow caps and sun-facing shading; fbm hills
- Two rows of procedural tiered pines plus framing foreground pines, swaying with a varying wind
- Two drifting cloud layers
- Lake with distorted reflections, ripple highlights and a sun/moon glitter path
- Day/night cycle (adjustable day length, or synced to the real clock), stars, moon phases, birds, fireflies
- Weather state machine (clear → cloudy → rain → storm) with overcast sky, rain streaks, lake ripples and lightning
- Autumn season (`#seed1234-autumn` or the Season menu): patchwork orange, red and gold hills, golden larches among the shoreline conifers, straw-colored grass, a first dusting of snow on the peaks, warmer light, falling leaves that tumble and swirl with the gusts (fewer in rain, dimmer at night) and a few floating near the bank, low dawn mist over the lake that burns off by late morning, a V of geese crossing every few minutes, and the cabin with its evening window light and chimney smoke
- Japanese garden in spring (`#seed1234-japan` or the Biome menu): a snow-capped volcanic massif in pastel haze, a pagoda on a hill and a torii on the far bank, a jade pond with a red drum bridge (taiko-bashi) between two stone-walled islets and a stone lantern, all reflected; cherry trees framing the scene, their blossom clumps lit from above (the sun's reflection fades when a canopy hides it), petals falling everywhere and floating on the pond, and hanafubuki gusts that send clouds of petals across; gentle spring showers (heavy rain instead of storms, no lightning); at night (yozakura) the lanterns light one by one around sunset, flicker, glow in the pond and warm the blossoms pink
- The garden in autumn (`#seed1234-japan-autumn`, momiji): the cherries turn to crimson and orange maples, ginkgos glow gold on the far bank and on an islet, the hills become a patchwork of reds and gold, red leaves fall and float on the pond (a gust sends a flurry of them), the grass goes straw-gold under fallen leaves, banks of valley mist drift past in the morning, the light turns golden through the afternoon into an amber sunset, and a large full moon rises over the lanterns at night
- The garden in summer (`#seed1234-japan-summer`): the cherries in deep green leaf, lotus pads and pink flowers in patches across the pond, hydrangeas (ajisai) on the islets, no snow on the massif and forest up its lower slopes, a heat haze that pales the distance through the day, clear mornings with thunderstorms (yūdachi) building in the late afternoon (the garden's only lightning), and fireflies (hotaru) over the pond at night
- The garden in winter (`#seed1234-japan-winter`): snow on the bridge, the islets, the stone lantern, the torii and the pagoda's roofs, bare cherry trees with snow along their branches, a yukitsuri rope cone over the islet pine, red camellias (tsubaki) as the one color on the islets and the bank, a pond frozen out from the near bank, snowfall and heavier snow (no blizzards), and the lanterns glowing on the snow at night
- Spring season (`#seed1234-spring` or the Season menu, "Spring thaw"): the snow line halfway down the peaks and streaking down the gullies as it melts, fresh light-green larches among the dark pines, green hills, wildflowers in the bank's grass, morning fog on the water, frequent showers (no thunderstorms), and, for half a minute after a shower clears, a rainbow opposite the sun that fades toward its ends and behind clouds
- Winter season (`#seed1234-winter` or the Season menu): snow-laden pines, snowy hills and banks, a partly frozen lake, snowfall and blizzards instead of rain and storms, and a log cabin whose window glows at dusk with smoke drifting from the chimney
- Pixel-art look: low-res render (~62k pixels), per-channel quantization with 4×4 Bayer dithering
- Lighting pass (on by default; `--no-lighting` in exports, `__lighting(false)` live, to turn it off): god rays at low sun that fall through the canopies and glow in mist and haze, a 1-pixel rim light on the sun-facing (or faintly moon-facing) edges of pines, the cabin, pagoda, torii and cherry trees, dust motes sparkling in the beams, and slightly deeper shadows at morning and golden hour
- Respects reduced motion: time stays still unless you scrub it, no lightning flashes

- Procedural nature audio (Web Audio, no samples; press **Sound**): wind bands that follow the gusts, lake lapping, rain hiss plus drop ticks, thunder after lightning (near or far), a dawn bird chorus from four synthesized call types, night crickets, the odd fish plop; in winter, a lighter, higher wind that builds into gusty blizzards with a hissing edge and a crackling fire by the cabin (soft breathing hiss, crackles and pops); in autumn, dry leaves rustling and skittering in the gusts, honking geese as a flock passes (heard even when it crosses in the dark), an owl at night that a distant one sometimes answers, crickets that slow down as the night cools, fewer songbirds and the cabin fire; in spring, a fuller dawn chorus, a cuckoo through the morning, a woodpecker drumming now and then, trickling and dripping meltwater, and a chorus of spring peepers from dusk to dawn (on the Crickets slider) instead of crickets. In the Japanese garden: the uguisu's hō-hokekyo (and its valley trill), white-eyes and bulbuls by day, a babbling stream, wind in the blossoms, a distant temple bell at dusk, a tree-frog chorus at night and soft rain plinking on the pond; in autumn the frogs and the uguisu fall silent, dry leaves skitter in the gusts, bell crickets (suzumushi) ring from dusk to dawn, and a deer calls from far across the valley at dusk, sometimes answered; in summer, cicadas by day (the sizzling aburazemi chorus and the minminzemi's "miiin-min-min"), higurashi calling "kana-kana-kana" at dawn and dusk, a glass wind bell (fūrin) that rings in the breeze, frogs at night and thunder in the afternoon storms; in winter, a hushed wind, the faint hiss of falling snow, a half-frozen stream, crows by day (sometimes answered from far off), the temple bell with a longer tail, and near silence at night (no insects or frogs). A **Sound mixer** sets each element's level (0–200%) and remembers it in your browser

## Export a video

The page exposes `window.__video(seconds)`, a deterministic version of the scene: one scripted day (night → dawn → clouds → rain → storm → sunset → night) with lightning and sound seeded from the world seed, rendered frame by frame plus offline audio. To reproduce an episode's soundtrack exactly, check out its tag (`ep01`, `ep02`, ...): the random details of the lake's sounds changed in December 2026, when the engine and each biome got their own random streams. Frames made before the lighting pass was switched on by default (December 2026, after tag `ep03`) have no god rays or rim light: check out the episode's tag, or pass `--no-lighting`.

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
python3 render_segment.py 0 9000 --name demo
python3 render_segment.py 9000 18000 --name demo
# audio (44.1 kHz stereo WAV)
python3 render_audio.py --name demo
# join and mux with two-pass loudnorm: measure the soundtrack, then apply one constant gain (linear mode)
cd ../renders/demo
LN=$(ffmpeg -hide_banner -nostats -i audio.wav -af loudnorm=I=-22:LRA=11:TP=-2:print_format=json -f null - 2>&1 |
  python3 -c 'import json,sys; s=sys.stdin.read(); m=json.loads(s[s.rindex("{"):s.rindex("}")+1]); print("measured_I={input_i}:measured_LRA={input_lra}:measured_TP={input_tp}:measured_thresh={input_thresh}:offset={target_offset}".format(**m))')
# the fade-out starts 4 s before the end: st = duration - 4. Check that the summary says "Normalization Type: Linear".
ffmpeg -f concat -safe 0 -i list.txt -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=11:TP=-2:linear=true:$LN:print_format=summary,afade=t=in:d=3,afade=t=out:st=596:d=4" \
  -ar 48000 -movflags +faststart -shortest ../demo.mp4
```

Episodes use linear mode because it keeps the soundtrack's own dynamics: a winter blizzard stays ~4.5 LU above steady snow, and calm sections keep their balance. If the summary says `Dynamic` instead, the soundtrack's loudness range is above 11 LU or its peaks don't leave room for the gain under −2 dBTP, and ffmpeg has fallen back to dynamic mode. Single-pass `loudnorm` (`-af "loudnorm=I=-22:LRA=8:TP=-2,..."`, as in the Extended edition below) is always dynamic: it rides the gain over a few seconds to keep the level within 8 LU, which flattens a blizzard to ~1 LU above snow. That's what Extended (sleep) editions want, an even level with no storm swelling up to wake anyone, so they keep the single-pass mux.

Everything a render produces goes into `renders/<name>/` (gitignored): segments named by frame range (`seg000000-009000.mp4`), `audio.wav`, a `.log` for each run, and `list.txt`, which every finished segment rewrites to list all finished segments in order for ffmpeg's concat demuxer (it warns about gaps or overlaps). `scene.txt` records the scene options, and a run whose options differ from it stops instead of mixing in. Without `--name`, the folder is named from the seed, biome (unless it's the lake), season, duration and a hash of the scene options. Segments are written as `.part` and renamed when complete. An explicit output path (`render_segment.py 0 9000 out.mp4`, `render_audio.py --out x.wav`) skips the folder.

Both scripts take the same scene options, which must match across every segment and the audio: `--seed` (default 1187), `--duration` in seconds (default 600; frames run up to duration × 30), `--biome lake|japan` (default `lake`), `--season summer|autumn|winter|spring` (both biomes have spring, summer, autumn and winter; default: summer for the lake, spring for the garden; `--winter` is short for `--season winter`), `--geese` (autumn: comma-separated times in seconds when a V of geese starts its ~36 s crossing, so crossings can be planned as chapters; default none), `--gusts` (comma-separated times in seconds when a strong ~18 s gust starts, a hanafubuki in the garden; default none), `--no-lighting` (turns off the lighting pass: god rays, rim light, dust motes, deeper low-sun shadows; on by default, and renders made before it was switched on, December 2026, after tag `ep03`, have none), `--plan` with the weather as JSON `[fraction, state]` steps (`clear`, `cloudy`, `rain`, `storm`, `flurries`), and `--tod-start` / `--tod-span` for the time of day at the first frame (0..1 of a day; 0.25 is sunrise, 0.75 sunset; default 0.19) and the fraction of a day the whole video covers (default 1). For example:

```sh
SCENE=(--seed 1187 --winter --plan '[[0,"clear"],[0.2,"flurries"],[0.35,"storm"],[0.5,"cloudy"],[0.6,"clear"]]')
python3 render_segment.py 0 9000 "${SCENE[@]}"
python3 render_audio.py "${SCENE[@]}"
```

The scripts stop with an error if the page throws or ffmpeg fails.

### Portrait Shorts

`render_segment.py --size WxH --scale N` sets the canvas and the nearest-neighbor upscale (default `320x180` × 8; other sizes get a suffix such as `seg009900-011100-180x320x6.mp4` and their own `list-180x320x6.txt`). A portrait canvas gets the page's portrait layout, which on its own shows only the left part of the world. `--pan X` slides the distant scenery (mountains, hills, shoreline pines, clouds, stars, sun, moon, glitter path, and their reflections) left by X screen heights, and `--world-aspect 1.7778` makes the sun and moon follow the 16:9 episode's path, so the window shows the same sky and lighting as the episode. The foreground (cabin, smoke, framing pines, snow) stays put. Both default to 0, which renders exactly as before.

The Short for Procedural Postcards #2 (5:30–6:10 of the episode, 1080×1920, 30 fps; the peak sits at world x ≈ 0.739, centered by `--pan 0.46`) was made with, from `tools/` (it needs its own `--name`, since `--pan` makes it a different scene from the episode's):

```sh
SCENE=(--name ep02-short --seed 1187 --duration 600 --winter --plan '[[0,"clear"],[0.16,"cloudy"],[0.24,"rain"],[0.30,"storm"],[0.36,"rain"],[0.42,"cloudy"],[0.48,"clear"],[0.72,"flurries"]]' --pan 0.46 --world-aspect 1.7778)
python3 render_segment.py 9900 11100 "${SCENE[@]}" --size 180x320 --scale 6
python3 render_audio.py "${SCENE[@]}"   # the full day's audio, the same as the episode's
cd ../renders/ep02-short
ffmpeg -i seg009900-011100-180x320x6.mp4 -ss 330 -t 40 -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=8:TP=-2,afade=t=in:d=1,afade=t=out:st=38.5:d=1.5" -ar 48000 -movflags +faststart -shortest ../procedural-postcards-02-short.mp4
```

### Extended edition: Winter Cabin Night (1 hour)

Procedural Postcards #2, extended: seed 1187, winter, 3600 s, 30 fps, 2560×1440, from 16:48 to 06:43 scene time. Like every Extended (sleep) edition, it uses the single-pass dynamic `loudnorm` for an even level (see above). Rendered from `tools/` in 9 parallel segments (12–18 min each on a 10-core Mac); the audio renders in a single pass (about 2 min, 1.1 GB peak):

```sh
SCENE=(--name ep02-long --seed 1187 --duration 3600 --winter --tod-start 0.70 --tod-span 0.58 --plan '[[0,"clear"],[0.10,"cloudy"],[0.14,"rain"],[0.20,"storm"],[0.26,"rain"],[0.40,"flurries"],[0.60,"clear"],[0.75,"flurries"],[0.90,"clear"]]')
for i in 0 1 2 3 4 5 6 7 8; do python3 render_segment.py $((i*12000)) $((i*12000+12000)) "${SCENE[@]}" & done; wait
python3 render_audio.py "${SCENE[@]}"
cd ../renders/ep02-long
ffmpeg -f concat -safe 0 -i list.txt -i audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
  -af "loudnorm=I=-22:LRA=8:TP=-2,afade=t=in:d=3,afade=t=out:st=3594:d=6" -ar 48000 -movflags +faststart -shortest ../procedural-postcards-02-long-winter-night.mp4
```

Measured chapters: 0:00 clear afternoon, 5:10 sunset, 8:24 snow begins, 12:08 blizzard, 15:38 blizzard eases, 24:08 flurries, 36:12 clear night and moon, 45:01 flurries return, 53:15 first light, 54:12 skies clear, 56:54 sunrise. Checks: 3600.000 s and 108,000 frames, no black frames, largest frame-to-frame luma change 0.2/255, −22.5 LUFS integrated, 8.0 LU range, −3.3 dBTP.

### Episode #3: Yozakura

Procedural Postcards #3: seed 1187, Japanese garden in spring, 600 s, 30 fps, 2560×1440, default time of day (04:34 through a full day), spring showers in the morning and two planned hanafubuki gusts. Two-pass linear `loudnorm`, like every episode. Rendered from `tools/` in 4 parallel segments (about 5 min on a 10-core Mac) plus the audio (about 3 min):

```sh
SCENE=(--name ep03-yozakura --seed 1187 --biome japan --season spring --duration 600 --plan '[[0,"clear"],[0.17,"cloudy"],[0.26,"rain"],[0.40,"cloudy"],[0.46,"clear"]]' --gusts 105,450)
for i in 0 1 2 3; do python3 render_segment.py $((i*4500)) $((i*4500+4500)) "${SCENE[@]}" & done; wait
python3 render_audio.py "${SCENE[@]}"
cd ../renders/ep03-yozakura   # then the two-pass linear mux above, with ../procedural-postcards-03-yozakura.mp4 as the output
```

Measured chapters: 0:00 before dawn, lanterns lit, 0:36 sunrise and dawn haze, 1:46 hanafubuki, 2:37 spring showers, 4:21 showers pass, 5:31 sunset, the lanterns light, 5:43 temple bell, 5:57 yozakura, 7:31 night hanafubuki. Checks: 600.000 s and 18,000 frames, clean decode, segment seams no different from neighboring frames, −22.0 LUFS integrated (linear), 6.1 LU range, −7.6 dBTP; the showers sit ~3 LU above the calm morning.

### Episode #4: Momiji

Procedural Postcards #4: seed 1187, Japanese garden in autumn, 600 s, 30 fps, 2560×1440, default time of day (04:34 through a full day), mostly clear with one short autumn shower in the early afternoon, and three planned gusts (morning, golden afternoon, night). Two-pass linear `loudnorm`, like every episode. Rendered from `tools/` in 4 parallel segments (about 5 min on a 10-core Mac) plus the audio (about 2 min):

```sh
SCENE=(--name ep04-momiji --seed 1187 --biome japan --season autumn --duration 600 --plan '[[0,"clear"],[0.30,"cloudy"],[0.35,"rain"],[0.43,"cloudy"],[0.49,"clear"]]' --gusts 130,305,450)
for i in 0 1 2 3; do python3 render_segment.py $((i*4500)) $((i*4500+4500)) "${SCENE[@]}" & done; wait
python3 render_audio.py "${SCENE[@]}"
cd ../renders/ep04-momiji   # then the two-pass linear mux above, with ../procedural-postcards-04-momiji.mp4 as the output
```

Measured chapters: 0:00 before dawn, lanterns lit, bell crickets, 0:36 sunrise and valley mist, 2:10 morning gust of falling leaves, 3:00 clouds, 3:30 autumn shower, 4:18 shower passes, 5:05 golden afternoon gust, 5:36 sunset, the lanterns light, 5:43 temple bell, 5:59 a distant deer, 6:00 the full moon rises, 7:30 night gust as the moon clears the maples. Checks: 600.000 s and 18,000 frames, clean decode, no black frames, segment seams no different from neighboring frames, largest frame-to-frame luma change 4.0/255 (in the morning gust), −22.0 LUFS integrated (linear), 7.0 LU range, −5.9 dBTP.

This is the last episode made with the WebGL version.

## Regression check

Changes that should leave existing seasons untouched (refactors, a new season, audio work) are checked against a reference build: `tools/check.py` records, for every biome and season, hashes of 48 export frames across the scripted day (16:9 and portrait, lighting on) plus 6 with lighting off, and a 60 s soundtrack; `tools/cmp.py` compares two recordings. Frames must match exactly; soundtracks may differ by up to 2 LSB on a few hundred samples (float rounding inside Chromium varies from run to run). From `tools/`, with the venv active (each recording takes about a minute per season):

```sh
python3 check.py /tmp/ref.json --rev HEAD   # the committed build (or a tag, e.g. --rev ep04)
python3 check.py /tmp/new.json              # the working tree (rebuilds dist/ first)
python3 cmp.py /tmp/ref.json /tmp/new.json  # lists differences; exits 1 if any
```

`--only japan-spring,lake-winter` limits a recording to some seasons; a season the reference build doesn't have yet is skipped.

Live audio load: `python3 audio_bench.py rev:HEAD dist` compares the audio thread's CPU time and node work of two builds playing the same scene (`--scene`, `--wx`, `--tod`), and `--mode buses` finds which mixer bus costs the most (see its `--help`).

## Ideas for later

- Slow sustained chords whose key/mode follows time of day
- More biomes (both have all four seasons now)
