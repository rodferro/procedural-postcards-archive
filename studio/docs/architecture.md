# Postcards Studio architecture

Postcards Studio makes a pixel-art still in three independent stages:

1. **Procedural geometry**: parametric generators build the scene in Blender from a recipe and named random streams.
2. **Authored shading**: emissive materials map a light value through hand-picked colour ramps. Cycles keeps the water
   physical, so the lake reflects the stylised colours.
3. **Pixel-art finishing**: host-side NumPy code turns saved render passes into the final image. It never re-renders.

Each stage writes a build folder with a manifest, and the next stage reads only that folder, so finishing can be
re-run or re-tuned without Blender.

```
recipe.json --(studio.py preview)--> scene.blend, raw previews           (look development)
recipe.json --(studio.py passes)---> scene.blend, passes/*.exr + *.npz   (one scene build, every target size)
passes ------(studio.py finish)----> final/*.png per preset x source x size, finish.json
finish ------(studio.py export)----> exports/<name>/<scene>_<preset>_<source>_<w>x<h>[_x<k>].png, export.json
everything --(studio.py verify)----> verify-<id>/report.json (pixel reproduction and regression checks)
```

## Layers and code

| Layer | Code | Knows about |
| --- | --- | --- |
| CLI and host orchestration | `studio.py`, `lib/build.py`, `lib/infra.py` | Build folders, manifests, the Blender launch |
| Random streams | `lib/streams.py` | Scene seed and stream names |
| Semantic roles | `lib/roles.py` | Role numbers, shared by Blender (object index) and finishing |
| Asset generators | `blender/assets/pine.py`, `canopy.py` | Local metres (or target pixels for canopy stands) |
| Landscape generators | `blender/landscape/terrain.py`, `bank.py`, `water.py` | World coordinates |
| Environment systems | `blender/environment/sky.py`, `clouds.py`, `atmosphere.py`, `style.py` | Sun, sky, haze, authored shading |
| Placement | `blender/placement/frame.py`, `scatter.py` | Screen-to-world conversion, density and clearings |
| Blender runtime | `blender/run.py`, `runtime.py`, `signature.py`, `passes.py` | Cycles settings, component fingerprints, pass output |
| Scene | `scenes/mountain-lake/scene.py` | The only code that knows this picture |
| Finishing | `lib/finish.py` | Pass arrays, roles, presets |
| Review and QA | `lib/compare.py`, `lib/verify.py`, `lib/reference.py`, `tests/` | Sheets, reproduction, checks, the WebGL reference |

**Generators** take a parameter dict (merged over their `DEFAULTS`) and a NumPy generator, and return geometry or
objects. They contain no scene values. **Scene code** reads the recipe, picks parameters, places things in screen
terms through `Frame`, and assigns materials. Every object is tagged with:
- a component (`studio_component`), used for signatures and regeneration;
- a role (`studio_role`, written to `pass_index`), used for masks in finishing.

## Recipe (`scenes/mountain-lake/recipe.json`)

Every artistic value lives in the recipe; the code holds defaults only. The top-level sections are:

| Section | Contents |
| --- | --- |
| `seeds` | `scene` (1187) and `overrides` (pin any stream to a fixed seed) |
| `camera` | Position, lens, sensor, aspect, and the horizon height on screen (0.36 of the frame from the bottom) |
| `sky` | Zenith and horizon colours, gradient, glow, disc, sun azimuth and elevation, colour and strength, diffuse `fill`, `horizon_glow`, `halos` (extra glows), `sun_glossy` (false hides the sun lamp from glossy rays, so it draws no smooth specular column on the water) |
| `atmosphere` | Haze colour, distance and maximum, altitude thinning (overridden by `style.atmosphere.steps`) |
| `clouds` | Cloud card layers: distance, screen band, stretch, threshold, two tones, `top_offset`, distortion |
| `terrain` | `far_range` and `hills` heightfields (extent, cell, kind, scale, octaves, amplitude, rise and fall, `landmarks`, `warp`, `lean`, `shore`) and their base looks |
| `water` | Body colour, roughness, ripple `style` (`bands`), band rows and width, tilt, streaks (`streak_rows`, `streak_width`, `streak_threshold`, `streak_tilt`), `ripple_steps`, `glitter` (the sun's sparkle path) |
| `bank` | Bank depth and water edge, soil and moss, grass `tufts`, `clumps`, `stones` |
| `vegetation` | Shared `material`, `shoreline` rows (silhouette pines), three `framing` pines in screen terms, `forest` (silhouette-pine forest, used only without `style.canopy`) |
| `style` | Authored shading (below) |
| `render` | Seed, threads, samples, denoise, filter, view transform, preview sizes |
| `passes` | Renders for finishing (name, size, samples) and `emission_sampling` |

The approved recipe is `recipe.json` (the 1D state). Milestone states are kept unchanged in `history/`
(`1a-baseline`, `1a1`, `1a2`, `1c`). Every feature added after a milestone is opt-in, so those recipes reproduce
their renders exactly.

### Authored shading (`style`)

- **`light`** `[azimuth, elevation]`: the art light. It sits on the sun's side but higher (28°) than the low backlit
  sun (5° up to 1C, 9.5° from 1D), so slopes read. The sun lamp, sky and reflections stay physical.
- **`far_range` and `hills`**:
  - `shade` is baked by the terrain generator into a per-vertex `light` attribute: `smooth_m` is the blur scale, which sets
    the size of the shapes the shading draws, and `shadow_m` and `shadow_k` control cast shadow.
  - `patch` adds noise variation.
  - The palettes are `rock`, `snow` and `palette`, each with ramp `stops`.
- **`forest`, `shoreline`, `framing`, `grass` and `canopy.material`**: foliage palettes. A tone is chosen by
  `0.8 * normal light + 0.3 * (vertex-colour lightness relative to the generator's foliage colour)`, plus `bias`.
  Trunks (vertex colours redder than green) get `trunk`.
- **`rim`**: a stepped, broken highlight on near trees, rendered as the `accent` AOV (1B and 1C). From 1D the
  approved recipe leaves it out: the near-pine rim is drawn in finishing instead (the `rim` step, below).
  - `amount` and `power` set how grazing a surface must be, and `azimuth_deg` the side it lights.
  - `break_scale` and `break_threshold` gate it to some branch clusters.
  - `min_z` keeps it off the lowest branches.
- **`atmosphere.steps`**: `[[distance_m, amount], ...]`, a constant haze per distance band.
- **`atmosphere.sun_glow`** (1D): the haze colour moves toward `color` by `amount` within `near_deg` of the sun, in
  `steps` flat steps.
- **`sun_warm`** (1D): lit tones (light value above `from`) move toward a warm `color` with sun proximity (`near_deg`,
  `steps`, `base`). `amounts` gives each surface its strength, or `[amount, from]`. On the far range only the rock
  is warmed, so the snowcap stays cool and crisp.
- **`stones`** (1D): the palette for the bank's stones (role `rock`).
- **`canopy`**: canopy stands for distant forest. `stand` takes the generator parameters in target pixels;
  `ref_width_px` (default 320) converts them to metres at each depth.

**Noise thresholds**: Blender's Noise Texture stays within about 0.3–0.7. Explicit thresholds (`break_threshold`,
`streak_threshold`) outside that range raise an error. Legacy derived thresholds (`1 - break_cover`,
`1 - streak_cover`) only add a warning to the build report, so the history recipes still reproduce.

## Asset and generator parameters

The authoritative list for each generator is its `DEFAULTS` dict, which has a comment per parameter.

| Generator | Main parameters |
| --- | --- |
| `pine.generate` and `pine.silhouette` | `height`, `width`, `crown_base`, `taper`, `whorls`, `whorl_jitter`, `clusters`, `cluster_arc_deg`, `gap`, `length_jitter`, `droop`, `thickness`, `core`, `tooth`, `asymmetry`, `lean`, `top_spike`, `trunk_radius`, `detail`, `foliage`, `translucency`, `foliage_jitter`, `inner_shade`, `trunk`, `skirt`, `skirt_height`. `silhouette` gives the same tree as two crossed cards, for trees 8–16 px tall. |
| `canopy.build_stands` | `width_px`, `body_px`, `spire_px`, `spire_gap_px`, `spire_aspect`, `fold`, `body_tilt`, `segments`, `foliage`, `tint_jitter` |
| `terrain` | See the recipe section above. `landmarks` take `x`, `y`, `height`, `radius`, `power`, `arms`, `arm_depth`, `arm_phase_deg` and `skew`; `shade` is the stylised light bake. |
| `bank` | `x_range`, `y_back`, `edge_y`, `edge_wander`, `top_z`, `grass_*`, `tufts`, `clumps` (blade fans), `stones` (faceted rocks, some in the shallows) |
| `water` | `style`, `color`, `roughness`, `band_*`, `streak_*`, `ripple_steps`, `glitter` (sparkle dashes in a path below the sun: `width`, `widen`, `fade`, `rows`, `stretch`, `threshold`, `core`, two colours) |
| `sky`, `clouds`, `atmosphere` | See the recipe section above. |
| `scatter.band` and `scatter.area` | Spacing (growing with depth), density noise scale and threshold, clearing scale and threshold |

**Asset-level assumptions to know about**:
- Canopy stand sizes are in pixels at a reference width.
- `style.foliage_material` detects trunks by vertex colour, which suits the pine generator's colours.
- Role numbers 0–10 are fixed in `lib/roles.py`. A recipe can add roles (`"roles": {"path": 11}`); the passes manifest
  records each build's table. How finishing treats each role is declared per scene (see Finishing roles below).

## Seed hierarchy

```
scene seed (recipe seeds.scene = 1187)
  -> stream seed = first 8 bytes of sha256("postcards-studio/v1/{scene seed}/{stream name}")
     (or seeds.overrides[name])
     -> numpy.random.default_rng(stream seed), owned by one component
        -> generator calls draw from it (and may derive sub-seeds, e.g. one per pine variant)
```

The streams are:

- `terrain.far_range`
- `terrain.hills`
- `landscape.bank`
- `landscape.water`
- `environment.clouds`
- `vegetation.shoreline`
- `vegetation.framing`
- `vegetation.forest` (silhouette forest or canopy stands)

A stream seed depends only on its name, so regenerating one component (`--set 'seeds.overrides={"vegetation.shoreline": 42}'`)
leaves the others unchanged. The 1A regeneration check confirmed this on geometry, materials and placement. The
Cycles seed (`render.seed`) is separate.

## Palettes and colour pipeline

| Stage | Colour handling |
| --- | --- |
| Authoring | Display sRGB hex values; `util.srgb()` converts them to scene-linear Rec.709. |
| Scene palettes | `style` ramps: 2–4 tones per region, chosen by an authored light value and emitted at strength 1. |
| Rendering | Cycles, view transform **Standard**, so an emitted colour appears exactly as authored (Filmic and AgX would shift the palette). |
| Passes | `combined` is scene-linear float32. Finishing converts it to display sRGB with the sRGB transfer function and clips at 1, which is exactly the Standard view (checked against Blender's PNGs to within 1 level). |
| Finishing | Works in display sRGB, with distances, grading and clustering in OKLab. The 8-bit sRGB to OKLab round trip is exact (checked on 636,056 colours). |

Finishing palettes are recovered, not re-authored. For each flat role, k-means in OKLab is seeded with that role's
most frequent colours in the supersampled render, so the palette lands on the authored tones after haze. Sky and
water get small palettes of their own. Accents get a 3-colour palette.

## Passes (`studio.py passes`, `blender/passes.py`)

The scene is built once and rendered at every size in `recipe.passes.renders`:
- native 320×180 and 640×360;
- 1280×720 supersampled at 16 samples, which serves 320 at 4× and 640 at 2×.

The component signature is taken before and after rendering, and the run fails if it changes. Each render is
written twice:
- as a multilayer EXR (for inspection);
- as an `.npz` holding `combined`, `role` (object index), `accent` (rim AOV), `streak` (water-streak AOV), `glint` (sun-glitter AOV, 1D) and `depth`. The
  passes manifest records the sun's screen position (`sun_screen`), which the 1D finishing steps need.

The masks come from object indices and AOVs, not from diffuse-light passes, which do not describe emissive, authored
shading. `emission_sampling: "NONE"` stops the emissive land from being sampled as a light source. On 1A.2 this gave
no systematic indirect light on the water, only noise, and the 640 render was about 30% faster.

## Finishing presets (`scenes/mountain-lake/finish.json`, `lib/finish.py`)

| Preset | Steps |
| --- | --- |
| F0 | Legacy WebGL treatment: 13 levels per channel, global 4×4 Bayer dither |
| F1 | Role-aware reduction (supersampled input), flat roles snapped to recovered palettes, accent palette, no dither |
| F2 | F1, plus an OKLab grade (greens toward sage and olive across the whole image, so reflections follow; framing pines darker), sky palette (8 colours, dither only within `dither_width` of a transition, `keep_err` protects the sun disc), water palette (10, no dither) |
| F3 | F2, plus cleanup: singletons and 1–2 px clusters inside a region, a horizontal mode filter over the water (5 px), a bank majority filter |
| F3n | F3 with no dither at all (the sky bands are flat); approved at 1B and 1C. It differs from F3 in about 1% of pixels, all in the sky. |
| **F3n-1d** | F3n plus a 10-colour sky and three 1D steps (below). **Default** from 1D. |

The 1D steps:
- **`edge_warp`**, after the sky palette: sky and cloud colours are displaced by a quantised value-noise offset
  field of up to 1 px, so long smooth contours become stepped, clustered pixel edges. Flat interiors are unchanged,
  and a clear zone around the sun keeps the disc round.
- **`sun_halo`**: authored rings around the sun disc, lighter sky blues (in 1D also a pale-yellow core), on sky
  pixels only and only where a ring is lighter than the pixel (so the disc stays). Ring edges are jittered by the
  same kind of quantised noise. It replaced render-side halos, which the sky palette collapsed into a grey disc.
- **`sun_disc`** (Phase 3): the disc and the pale-yellow ring around it as authored concentric pixel circles, centred
  on the sun's position snapped to the pixel grid, so the sun is round and symmetric at 320 and 640. In 1D the
  jittered core ring made it lumpy.
- **`rim`**, last: a 1 px rim on the near pines. A pine pixel whose neighbour one step toward the sun (8 directions) is
  not pine takes an authored tone by distance from the sun; tips open above take brighter `tip_colors`.

The glint AOV is merged into the accent mask, so the glitter sparkles are protected from snapping and cleanup.

### Finishing roles (Phase 3)

`finish.py` names no role. Each scene's `finish.json` has a `_roles` block, resolved with the build's role table into
a `RoleSet`:
- **`kind`**: `flat` (block-majority reduction, a palette recovered from the supersampled render, cleanup) or
  `continuous` (block-mean reduction, its own small palette).
- **`groups`**: which steps act on the role. `water` (`water_horizontal`, `water_hmode`), `majority` (`bank_majority`),
  `near` (the grade's `near_value` / `near_chroma`), `rim_target` and `rim_occluder` (`rim`).
- **`{"as": other}`**: the role is finished exactly as another; its pixels are folded into that role first.

A scene without `_roles` gets the behaviour from before Phase 3, so historical builds reproduce. Preset fields that
list roles accept names or numbers.

**Adding a role** takes no finishing change:
1. Add the role to the recipe's `roles` and tag objects with it.
2. Declare it in `_roles`.

The meadow's path is the example: it has its own role, `path`, declared `{"as": "bank"}`.

The supported preset is F3n-1d (on 1D passes; `sun_halo` and `rim` are skipped on passes without `sun_screen`).
F0–F3n are kept as comparison controls. Supersampled input is preferred. The defaults in `_export` are F3n-1d,
supersampled, 640×360, ×4 enlargement (2560×1440).

**Determinism**:
- Repeat finishes are byte-identical, with no randomness.
- k-means is seeded from frequency or lightness order.
- Ties in mode filters resolve in sorted order.
- Parameters, input hashes, output hashes, colour counts and timings are recorded in `finish.json`.

## Verification

| Check | How | Where |
| --- | --- | --- |
| Unit tests (no Blender) | Threshold validation, streams, grade locality, reduction, cleanup thin-feature preservation, targets, preset and recipe sanity | `tests/test_studio.py` |
| Milestone baselines | Rebuild each `history/` recipe and compare decoded-pixel hashes | `verify`, `expected.json` `baselines` |
| Approved output | Build passes from `recipe.json`, finish every preset, compare all 24 images | `verify`, `expected.json` `approved` |
| Effects present | Water-streak fraction, glitter AOV pixel count and the finishing rim's pixel count (F3n-1d) within `checks.effects` | `verify` |
| Same geometry at every size | Signature before and after renders (passes); preview and passes builds match in geometry and placement; native role masks agree with reduced supersampled ones (98.7% or more, the rest are edge pixels) | `passes`, `verify` |
| Palette locality | The grade changes no pixel outside its hue window except the framing-pine role | `verify`, unit tests |

The pixel hashes hold for the pinned Blender build on the same platform, rendering on the CPU
(`expected.json` `_platform`).

## Borrowed from Lost Paperbacks

These were copied and reduced; Studio has no runtime link to Lost Paperbacks.

| Pattern | Lost Paperbacks | Studio |
| --- | --- | --- |
| Blender discovery and pin | `scripts/render_scene.py` `discover_blender`, `preflight` (version and build hash) | `lib/infra.py` `discover_blender`, `blender_version`; the pin is a constant, not per baseline |
| Headless launch | `--background --factory-startup --python-exit-code 1`; a per-build `TMPDIR`, `BLENDER_USER_RESOURCES` and `XDG_CACHE_HOME`; logged subprocess | `infra.blender_env`, `infra.run_blender` |
| Clean Blender state | `src/lost_paperbacks/blender/runtime.py` (factory reset, preferences, render settings) | `blender/runtime.py` (reduced to Cycles stills) |
| Build records | `src/lost_paperbacks/manifest.py` (`sha256`, `source_hashes`, atomic `write_json`); never-overwritten build folders | `lib/infra.py`, `lib/build.py` |
| Baseline verification | `verify_baseline` against a baseline manifest; scene `checks.py` regression stages | `lib/verify.py` with `expected.json` (decoded-pixel hashes plus effect, geometry and palette checks) |
| Review sheets | Labelled comparison sheets | `lib/build.py` `labelled`, `lib/compare.py` |

These were deliberately not borrowed:
- the episode, audio and score pipeline;
- the JSON-schema config validation;
- the parity checkpoints;
- the painted-texture finishing;
- the Node tooling;
- a shared package between the projects.
