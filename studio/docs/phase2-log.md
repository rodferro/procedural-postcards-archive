# Phase 2 log: alpine meadow

Measured against `9615df8` (Phase 1 approved). The targets are in [phase2-plan.md](phase2-plan.md).

## Session 1: looks extraction and blockout

**Done:**
- **`blender/environment/looks.py`** (new, 210 lines): the lake's reusable looks and placements, moved out of the
  lake's `scene.py` unchanged:
  - `mountain_material`, `patch_material`, `ground_materials`, `pine_material`;
  - `pine_rows`, `screen_pines`, `silhouette_forest`, `canopy_forest`.

  The lake's `scene.py` went from 262 to 97 lines. `verify` (four milestone baselines and all 24 approved images)
  is pixel-identical after the move.
- **`blender/landscape/path.py`** (new generator, 169 lines): a Catmull-Rom ribbon with noise bends, ragged edges and
  a worn centre. It is laid onto any ground meshes by BVH ray casting, so `bank` and `terrain` needed no change.
  `inside()` and `carve()` clear the grass, stones and pines standing on the path.
- **`scenes/alpine-meadow/`:**
  - recipe (seed 4021), `scene.py` (90 lines, composition only), and `finish.json`, a copy of the lake's.
  - Ground layers: a snowy two-peak massif (`terrain`), forested hills (`terrain`, `canopy_forest`), a rolling
    meadow (`terrain`), and a foreground of grass and stones (`bank`, with no water behind it).
  - The winding path; scattered pine groups (`pine_rows`), a hand-placed group on the left, and a near framing pine.
- **Builds:** 5 preview builds and 1 passes build. The F3n-1d preset was applied unchanged.

**Shared-code changes (target 3):**
1. `lib/build.py`, 8 lines: the preview sheet skips the WebGL reference when a scene has none, and takes its title
   from the recipe. It is tooling only: no render or finishing output changes.

**Metric snapshot:**

| Metric | Now | Target |
| --- | --- | --- |
| Existing asset modules used, unmodified | 10 of 10: `pine`, `canopy`, `terrain`, `bank`, `sky`, `clouds`, `atmosphere`, `style`, `scatter`, `frame` | — |
| Reuse share | 10 of 12 = 83% (new: `looks`, `path`); with the planned wildflowers, 10 of 13 = 77% | ≥ 70% |
| New generators | 1 (`path`), plus the `looks` module, counted as new for reuse | ≤ 3 |
| `lib/finish.py` diff | 0 lines | 0 |
| Scene-specific code | meadow `scene.py` 90 lines; lake `scene.py` 97 lines | — |
| Lake `verify` | pass (pixel-identical) | pass |
| Sessions used | 1 | ≤ 3 |

**Review sheet:** `builds/alpine-meadow/review-s1/blockout-vs-lake.png`.

**Open for session 2:**
- The sun sits behind a cloud: move the sun or the clouds.
- The lake-tuned grade turns the meadow olive. Its settings are configuration in the meadow's own preset.
- The massif could be bolder: more height, a lower snow line.
- The foreground tufts read as dark sprigs; the wildflowers should carry the foreground.
- The texture change where the foreground ground meets the meadow terrain is softened but still visible.

## Session 2: first candidate

**Done, against the session 1 list and the review notes:**
- **Sun:** moved to azimuth −3°, elevation 13.5°, clear of the clouds. The disc is larger (2.1°), so it reads
  rounder through the finishing halo, which is unchanged.
- **Colour grade:** the meadow's own preset `M1` (configuration in its `finish.json`) is F3n-1d with chroma 0.92
  and hue shift −2 instead of 0.78 and −6, so the greens stay alpine rather than olive. It also has a 6-colour accent
  palette for the flowers. It is the meadow's export default.
- **Massif:** a wider ridged range with deeper arêtes (`arm_depth` 0.4), more ridged noise (amplitude 2200, warp
  1200), and a lower snow line (1750 m). The left hill is lower and set apart, so the mountains' foot shows above its
  forested crest.
- **Wildflowers:** `blender/assets/wildflowers.py`, the second new generator (95 lines).
  - Drifts from `scatter.area`, each mostly one colour (yellow, white, violet, pink), with strays.
  - Camera-facing heads sized in target pixels, written to the accent AOV, so finishing protects them.
  - They carry the foreground and hide the seam between the foreground strip and the meadow terrain.
- **Pine variety:** `looks.pine_rows` takes an optional `vary` (whorls, lean, crown base, taper, asymmetry, droop,
  skirt, drawn per variant). The hand-placed groups set these per tree.
- **Middle meadow:** `looks.patch_material` takes optional `value_patches`: flat steps of the light value from large
  noise, used for cloud shadows and sunlit patches. The foreground strip now ends at 30 m instead of 44 m, so the
  shaded meadow terrain covers more of the middle distance. (It had been the strip's two flat tones that made the
  plane look flat.)
- **Path:** a 4-tone palette with dark edges and a light worn centre, `narrow` 0.45 (narrowing on top of
  perspective), and small stones along its edges. The stone mesh code is copied from the bank generator's
  (about 15 lines); reusing it directly would have meant changing `bank.py`.
- **Warmth on the sun-facing slopes:** `sun_warm` reaches 40° from the sun, with more warmth on the meadow, hills and
  pines. The far range is held at 0.24, because more made the peak's flank mauve, as happened on the lake.

**Builds:** 3 preview builds and 5 passes builds with finishes (s2a–s2f).

**Shared-code changes (target 3):** none this session.
- `looks.py` and `path.py` changed, but both are Phase 2 modules, already counted as new.
- The `looks.py` additions are optional parameters the lake doesn't use, so the lake `verify` stays pixel-identical.

**Metric snapshot:**

| Metric | Now | Target |
| --- | --- | --- |
| Existing asset modules used, unmodified | 10 of 10 | — |
| Reuse share | 10 of 13 = 77% (new: `looks`, `path`, `wildflowers`) | ≥ 70% |
| New generators | 2 (`path`, `wildflowers`), plus `looks`, counted as new | ≤ 3 |
| `lib/finish.py`, `lib/roles.py` diff | 0 lines | 0 |
| Shared-code changes | 1 in total (`lib/build.py`, session 1) | minor only |
| Code copied between library modules | about 15 lines (the rock mesh, from `bank` into `path`) | reported |
| Scene-specific code | meadow `scene.py` 98 lines; lake `scene.py` 97 lines | — |
| Lake `verify` | pass (pixel-identical) | pass |
| Sessions used | 2 | ≤ 3 |

**Review sheets:** `builds/alpine-meadow/review-s2/` (`candidate-vs-lake.png`, `s1-vs-s2.png`, `crops.png`).

**Known weaknesses of the candidate:**
- **Sun core:** it reads slightly diamond-shaped inside the halo (the deferred finishing issue).
- **Rim:** the near pine's rim is short, because the sun is high and almost central. The lake's backlit rim was a
  big part of its atmosphere.
- **Atmosphere:** the meadow has no equivalent of the lake's glitter path, so it has less atmosphere than the lake.
- **Flowers:** at 320 they read partly as speckle.

## Session 3: polish to the gate

**Done, against the session 2 review:**
- **Middle meadow:** the patch material takes optional `breakup` layers: fine noise, about 7 m and 1.7 m, with
  distortion, added to the light value. Tone edges are now ragged and clustered instead of following long smooth
  contours. The value patches use distortion and more detail. Two gentle rises (terrain `landmarks`, 7–9 m high)
  catch the light on their sun side. The meadow's tone stops moved down (0.5 / 0.7 / 0.88), because the near meadow
  had sat entirely in the darkest tone.
- **Flowers:** drifts fade at their edges: a candidate is kept with probability vigour^1.5, from `scatter.area`'s
  in-drift vigour. Drifts are smaller (3.5 m), with a higher threshold, and the colour noise follows the drift scale
  with fewer strays. Fewer flowers overall, in clumps separated by plain grass.
- **Value structure:** the patch material takes an optional `near_shade` (the light value lowered toward the camera).
  The foreground strip is cut to the bottom of the frame (6–11 m) and uses the meadow's dark tones; the blades are
  darker and cooler. The middle ground now carries the light.
- **Near path:** 9 columns across instead of 5; the worn centre wanders side to side (`centre_wander`); mottled wear
  (`mottle`); more ragged edges. Grass is left over the path's edges (carve margin −0.12 m), so they fray.
- **Verification:** the meadow has its own `expected.json`:
  - 28 pinned images (the lake's presets as controls, plus M1);
  - flower accent minimums and finishing-rim minimums;
  - the role-agreement and palette-locality checks.

  The meadow `verify` passes, and it matches the reviewed build. Two unit tests cover the meadow's configuration
  (preset steps, existing roles only).

**Builds:** 7 passes builds with finishes (s3a–s3g), plus two meadow and one lake `verify` runs.

**Shared-code changes (target 3):**
2. `lib/verify.py`, 1 line: the water-streak range is optional, so a scene without water can be verified. This was
   anticipated in the plan.

`looks.py`, `path.py` and `wildflowers.py` changed, but all three are Phase 2 modules. The `looks.py` additions are
optional, and the lake `verify` is pixel-identical.

**Review sheets:** `builds/alpine-meadow/review-s3/`:
- `gate-vs-lake.png`, `s2-vs-s3.png`, `crops.png`;
- enlargements at ×4 and ×8.
