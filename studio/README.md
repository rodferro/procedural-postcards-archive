# Postcards Studio

Postcards Studio makes procedural pixel-art stills in Blender from reusable parametric generators. It works in three
independent stages:
1. procedural geometry;
2. authored (banded, emissive) shading rendered in Cycles;
3. a separate pixel-art finishing stage, run from saved render passes.

Phase 1 recreates the Procedural Postcards mountain lake (seed 1187, a clear summer morning at 07:12) as one still.
The WebGL project in the parent folder is untouched and serves only as an artistic benchmark.

**Status: Phase 1 complete (milestones 1A to 1D).**
- **Approved output:** finishing preset F3n-1d on supersampled input, at 640×360 (also supported: 320×180). 1D added
  sun light (glow, a glitter path on the water, warm sun-facing surfaces), a stepped sky, a thinner bank with stones
  and grass clumps, and a continuous rim on the near pines.
- **Milestone states:** kept in `scenes/mountain-lake/history/` and still reproduce pixel for pixel.
- **Phase 2:** a second scene, `scenes/alpine-meadow/` (a winding path, wildflower drifts, scattered pines), built from
  the same library; see [docs/phase2-report.md](docs/phase2-report.md). Build it with `--scene alpine-meadow`.
- **Phase 3 (in progress):**
  - Part A: finishing roles declared per scene, and a round sun disc.
  - Part B: a lake animation test.

  See [docs/phase3-plan.md](docs/phase3-plan.md).

| Document | Contents |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | Stages, code layout, recipe, generator parameters, seed hierarchy, palettes and colour pipeline, passes, finishing presets, verification, what was borrowed from Lost Paperbacks |
| [docs/phase1-report.md](docs/phase1-report.md) | Milestones, decisions, verification results, rendering costs, limitations, unresolved artistic issues, backlog, what Phase 1 demonstrated and what it has not |
| [docs/phase2-plan.md](docs/phase2-plan.md), [phase2-log.md](docs/phase2-log.md), [phase2-report.md](docs/phase2-report.md) | Phase 2 targets, session log, final metrics |
| [docs/phase3-plan.md](docs/phase3-plan.md), [phase3-log.md](docs/phase3-log.md) | Phase 3 plan and session log |

## Setup

These steps need the network once. After that, everything runs offline, assuming the dependencies below are installed.

```sh
cd studio
python3.12 -m venv .venv                  # Python 3.12 (e.g. Homebrew python@3.12)
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium     # only for capturing or verifying the WebGL reference
```

Blender **5.3.0, build `02f0899d78e3`** is pinned. Studio finds it through, in order:
1. `--blender`;
2. `BLENDER_EXECUTABLE`;
3. `PATH`;
4. `/Applications/Blender.app`.

A different build stops the run unless you pass `--allow-blender-mismatch`, which is recorded in the manifest.

## Reproducing the mountain lake

Run these from `studio/`. Each command writes a new, never-overwritten folder under `builds/mountain-lake/`
(gitignored) and prints its path.

```sh
# 1. build and render the finishing passes: one scene build, native 320x180 and 640x360, and 1280x720 supersampled
.venv/bin/python studio.py passes --build-id lake
# 2. finish: every preset in scenes/mountain-lake/finish.json, on native and supersampled input, at both sizes
.venv/bin/python studio.py finish --passes passes-lake --build-id lake           # or: --preset F3n F3
# 3. export the approved image (defaults: F3n-1d, supersampled, 640x360, x4 enlargement to 2560x1440)
.venv/bin/python studio.py export --finish finish-lake                           # --preset F3n --res 320 --scale 8 ...
# 4. check reproduction and regressions (about 2.5-4 minutes on an idle machine; non-zero exit status on failure)
.venv/bin/python studio.py verify --build-id lake
.venv/bin/python -m unittest discover -s tests -t .                              # fast host-side tests, no Blender
```

Exports are named `<scene>_<preset>_<source>_<w>x<h>.png` (plus `_x<k>` for the enlargement), with `export.json`
recording the preset parameters and source builds.

Other commands:

```sh
.venv/bin/python studio.py preview --build-id NAME     # look development: build, save scene.blend, raw previews
.venv/bin/python studio.py preview --recipe scenes/mountain-lake/history/1a2-recipe.json   # a milestone state
.venv/bin/python studio.py preview --set 'seeds.overrides={"vegetation.shoreline": 42}'   # regenerate one component
.venv/bin/python studio.py pines --build-id NAME       # pine generator sheets at projected sizes
.venv/bin/python studio.py compare --no-diag --build finish-NAME:F3n-1d-ss "F3n-1d" --build preview-NAME "raw" --out NAME
.venv/bin/python studio.py verify-reference            # re-capture the WebGL reference frame and compare pixels
```

`compare` takes the following sources:
- `preview-*` builds;
- `finish-ID:PRESET-SOURCE` (finished images);
- `passes-ID:native` (raw passes).

Its sheets show 320 and 640, enlarged with nearest neighbour. Without `--no-diag` they add the legacy diagnostic
quantization.

A build folder holds:
- `resolved-recipe.json`;
- `scene.blend`;
- `raw/` or `passes/`;
- `reports/`;
- `runtime/` logs;
- `manifest.json`: recipe hash and overrides, stream seeds, Blender and host versions, git state, source hashes,
  timings, per-component signatures, and SHA-256 for every artifact.

A finish folder holds:
- `final/` (native-resolution PNGs);
- `x/` (enlargements);
- `finish.json`.

## Layout

| Path | Role |
| --- | --- |
| `studio.py`, `lib/build.py`, `lib/infra.py` | CLI, build folders, manifests, Blender launch |
| `lib/streams.py`, `lib/roles.py` | Named random streams; semantic roles shared by Blender and finishing |
| `blender/assets/` | **Asset generators**: `pine` (full and silhouette conifers), `canopy` (stands for distant forest), `wildflowers` (drifts) |
| `blender/landscape/` | **Landscape generators**: heightfield `terrain` (with the stylised light bake), `bank` with grass, clumps and stones, `water` (with the sun glitter path), `path` (a winding ribbon draped over any ground) |
| `blender/environment/` | **Environment systems**: `sky`, `clouds`, `atmosphere` (aerial perspective, stepped or continuous, optional sun glow), `style` (authored shading, sun-facing warmth), `looks` (reusable materials and placements) |
| `blender/placement/` | `frame` (screen and world conversion), `scatter` (rows and areas with density and clearings) |
| `blender/run.py`, `runtime.py`, `signature.py`, `passes.py`, `pine_sheet.py` | Blender entry point, Cycles settings, component fingerprints, finishing passes, pine sheets |
| `lib/finish.py` | Pixel-art finishing from saved passes (NumPy only) and `export` |
| `lib/verify.py`, `tests/` | Reproduction and regression checks; unit tests |
| `lib/compare.py`, `lib/reference.py` | Review sheets; capture of the WebGL reference |
| `scenes/mountain-lake/` | `recipe.json` (approved), `scene.py` (the only code that knows this picture), `finish.json` (presets, export defaults, review crops), `expected.json` (verification hashes and thresholds), `history/` (milestone recipes, 1A to 1C), `studies/` (the 1A.2 study recipe), `reference/` (WebGL frame and capture metadata) |
