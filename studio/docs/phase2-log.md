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
