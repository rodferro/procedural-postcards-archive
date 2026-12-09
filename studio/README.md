# Postcards Studio

Composed procedural pixel-art stills built in Blender from reusable parametric generators. Phase 1 recreates the
Procedural Postcards mountain lake (seed 1187, summer, 07:12, clear) as one still. The WebGL project in the parent
folder is untouched and is used only as an artistic benchmark.

**Status: milestone 1B (pixel-art finishing).** Packaging and QA (1C) is not built yet. Earlier milestones are kept as
recipes in `scenes/mountain-lake/history/`: `1a-baseline-recipe.json`, `1a1-recipe.json` and `1a2-recipe.json` (the
approved pre-finishing baseline). Every later feature is opt-in, so all three still reproduce their renders pixel for
pixel. `recipe.json` is the 1B state: 1A.2 plus the material adjustments listed under "Finishing".

## Setup

These steps need the network once. After that, builds run offline, assuming the dependencies below are installed.

```sh
cd studio
python3.12 -m venv .venv                  # Python 3.12 (e.g. Homebrew python@3.12)
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium     # only for capturing or verifying the WebGL reference
```

Blender **5.3.0, build `02f0899d78e3`** (pinned). It is found through `--blender`, `BLENDER_EXECUTABLE`, `PATH`, or
`/Applications/Blender.app`. A different build stops the run unless you pass `--allow-blender-mismatch`, which is
recorded in the manifest.

## Commands

```sh
.venv/bin/python studio.py preview --build-id NAME     # build the scene, save scene.blend, render previews
.venv/bin/python studio.py pines --build-id NAME       # pine variation sheets at projected sizes
.venv/bin/python studio.py preview --set 'seeds.overrides={"vegetation.shoreline": 42}'   # regenerate one component
.venv/bin/python studio.py preview --recipe scenes/mountain-lake/history/1a-baseline-recipe.json   # the 1A baseline
.venv/bin/python studio.py preview --recipe scenes/mountain-lake/history/1a1-recipe.json         # the 1A.1 state
.venv/bin/python studio.py preview --set 'style.mode="eevee"' --set style.eevee_scale=1.6         # EEVEE study route
.venv/bin/python studio.py compare --build preview-t5 "1A" --build preview-NAME "1A.1" --out NAME   # study sheets
.venv/bin/python studio.py passes --build-id NAME      # finishing passes: native 320/640 and 1280x720, one scene build
.venv/bin/python studio.py finish --passes passes-NAME --build-id NAME   # all presets in finish.json (or --preset F3n)
.venv/bin/python studio.py compare --no-diag --build finish-NAME:F3n-ss "F3n" --out NAME   # finished-image sheets
.venv/bin/python studio.py verify-reference            # re-capture the WebGL frame and compare pixels
```

Each run writes a new `builds/<scene>/<mode>-<id>/` folder (gitignored) and never overwrites an existing one. A build
folder holds:
- `resolved-recipe.json`
- `scene.blend`
- `raw/`
- `reviews/`
- `reports/blender-*.json`
- `runtime/` logs
- `manifest.json`: recipe hash and overrides, stream seeds, Blender and host versions, git state, source hashes,
  stage timings, per-component signatures, and SHA-256 for every artifact.

## Layout

| Path | Role |
| --- | --- |
| `studio.py`, `lib/` | Host side: CLI, build folders, manifests, Blender launch, review sheets, reference capture. |
| `lib/streams.py` | Named random streams: `sha256(scene seed, name)`, so components can't shift each other. |
| `blender/assets/pine.py` | **Asset generator**: a placeable object in local metres (conifer from branch clusters). |
| `blender/assets/canopy.py` | **Asset generator** (1A.2): canopy stands, an abstract alternative for distant forest, sized in target pixels. |
| `blender/environment/style.py` | 1A.2 stylised shading: an authored light value through constant colour ramps (or EEVEE's light via Shader to RGB). |
| `blender/landscape/` | **Landscape generators** in world coordinates: heightfield `terrain`, near `bank` with grass, `water`. |
| `blender/environment/` | **Environment systems**: `sky` (world and sun), `clouds` (cards), `atmosphere` (per-material aerial perspective). |
| `blender/placement/` | **Placement**: `frame` (screen and world conversion for composing), `scatter` (gappy rows). |
| `blender/run.py`, `runtime.py`, `signature.py` | Blender entry point, Cycles settings, component fingerprints. |
| `blender/passes.py`, `lib/finish.py` | 1B: render passes (Blender) and pixel-art finishing from saved passes (host, NumPy only). |
| `scenes/mountain-lake/` | `recipe.json` (every artistic value), `scene.py` (the only code that knows this picture), `finish.json` (finishing presets), `reference/`, `history/`. |

## Colour pipeline (current)

- **Authored colours** are display sRGB hex values, mostly sampled from the reference. `util.srgb()` converts them to
  scene-linear Rec.709 for Blender.
- **Rendering**: Cycles renders scene-linear. The view transform is **Standard** (no look, exposure 0), so a material
  or emission colour appears on screen as authored. Filmic and AgX would shift the hues the palette is built from.
- **PNG previews** are display-referred sRGB, 8-bit.
- **Lighting**: the sky, clouds and haze are emission (strength 1), so they show their authored colour. Lit surfaces
  depend on the sun (strength 4) and the sky fill (0.8 of the sky for diffuse rays; camera and glossy rays see it at
  full strength, so the lake reflects the real sky).
- **Stylised materials (1A.2, `style` in the recipe)**: mountains, hills, trees, canopy, grass and bank are
  emission. Their colour is a constant ramp of authored tones (2-4 per region), indexed by a light value from an
  **art light** (`style.light`, azimuth and elevation), not by the sun lamp. Terrain bakes that value per vertex from a
  smoothed heightfield (`shade.smooth_m` sets the size of the shapes it draws; `shadow_m` casts shadows). Trees use
  their normals and vertex colours. The art light comes from the sun's side but is higher and more lateral than the
  5° backlit sun, so slopes read; the sun lamp, sky and reflections stay physical. Haze is stepped by distance
  (`style.atmosphere.steps`). Water stays a Cycles glossy surface, so it reflects the stylised colours.
- **Passes (1B)**: `combined` is scene-linear Rec.709 (float32). Finishing converts it to display sRGB with the sRGB
  transfer function and clips at 1, which is exactly the Standard view (checked against Blender's PNGs: within 1 level).
  All palette work happens in display sRGB, with distances, grading and clustering in OKLab. Output is 8-bit sRGB PNG.

## Finishing (1B)

`studio.py passes` builds the scene once and renders native 320x180, native 640x360 and a 1280x720 supersampled frame
(16 samples) from it; the component signature is taken before and after and the run fails if it changes, so every
size sees the same geometry, materials and placement. Each render is a multilayer EXR plus an `.npz` with `combined`,
`role` (object index = semantic role), `accent` (custom AOV: where the rim highlight fires) and `depth`. Masks come
from object indices and an AOV, not from diffuse-light passes, which no longer describe the emissive, authored shading.

`studio.py finish` runs presets from `scenes/mountain-lake/finish.json` on native and supersampled input at both sizes,
and records presets, overrides, input hashes, output hashes, colour counts and timings in `finish.json`. Output is
deterministic (repeat runs are byte-identical). Steps (see `lib/finish.py`): role-aware supersampled reduction (flat
roles take the block's most frequent colour, sky and water its mean, accents win blocks they cover); legacy WebGL
quantisation (F0); a whole-image OKLab grade (greens toward sage and olive, so reflections change with what they
reflect) and darker framing pines; per-role palettes recovered from the supersampled render (k-means seeded with its
most frequent colours, so they land on the authored tones); small sky and water palettes with optional dither only
near the midpoint between two colours; protected accents (rim AOV, and sky/water pixels far from the palette such as
the sun disc) on a 3-colour palette of their own; and cleanup (specks of 1-2 pixels inside one region, horizontal
mode filtering of the water, a bank majority filter).

Material adjustments for 1B (in `recipe.json`; `history/1a2-recipe.json` keeps the approved baseline):
- `style.rim`: `break_threshold`, `azimuth_deg` and `min_z`. In 1A.2 the rim's break gate (`1 - break_cover` = 0.75)
  sat above the noise's range, so it never fired; the rim now lights a few upper-left branch tips on all three pines.
- `passes.emission_sampling: "NONE"`: emissive land is not sampled as a light source. Measured on 1A.2: no
  systematic indirect light on the water (mean change about 0, 28 pixels above 8 levels, all sampling noise), and
  the 640x360 render is about 30% faster.
- `water.streak_threshold` (1A.2) was added for the same reason as the rim: `1 - streak_cover` was above the noise.

## Borrowed from Lost Paperbacks (copied and reduced; no runtime link)

- **Blender launch**: discovery and version pin, `--background --factory-startup --python-exit-code 1` with a
  per-build `TMPDIR`, user and cache folder, and logged subprocesses.
- **Builds**: atomic JSON writes, SHA-256 manifests, never-overwritten build folders.
- **Review sheets**: labelled comparison sheets.

The full list of what was borrowed, adapted and deliberately left out comes in 1C.
