# Phase 2 plan: an alpine meadow from the existing library

**Status:** plan, awaiting approval. No Phase 2 code has been written.

**Question Phase 2 answers:** is a second, independent scene substantially cheaper to make than the first, because
the Phase 1 library is reusable? If the targets or the quality gate below are missed, the approach for Postcards is
reconsidered rather than the engine extended further.

**Baseline:** commit `9615df8` (Phase 1 approved, the 1D state). Every metric is measured against it.

## Targets

These were fixed before any Phase 2 work started and will not be changed during it.

| # | Target | How it is measured |
| --- | --- | --- |
| 1 | At least 70% of the assets used are reused unmodified | An asset is a library module that builds something visible in the picture: an asset generator (`blender/assets/`), a landscape generator (`blender/landscape/`), an environment system (`blender/environment/`) or a placement module (`blender/placement/`), counted only if the meadow uses it. Reused unmodified means `git diff 9615df8 -- <file>` is empty at the end of Phase 2. New modules count in the denominator as not reused. |
| 2 | At most 3 new generators | New generator modules under `blender/assets/`, `blender/landscape/` or `blender/environment/`. |
| 3 | No changes to the finishing code; only minor changes to shared rendering code | `git diff 9615df8 -- lib/finish.py` is empty. Each change to other shared code (`blender/util.py`, `noise.py`, `runtime.py`, `passes.py`, `run.py`, `signature.py`, `lib/*.py`, `lib/roles.py`) is listed with its size and reason. "Minor" means a small generalisation or fix, not a new feature, and the lake stays pixel-identical under `verify`. New presets in the meadow's own `finish.json` are configuration, not finishing code. |
| 4 | A first acceptable still within 3 working sessions | A session is one working conversation that ends at a review stop. This planning session does not count. "Acceptable" means it passes target 5. Wall time and render counts are logged per session. |
| 5 | Quality gate: a still you would publish, judged side by side with the approved lake frame | A sheet showing the meadow and the approved lake (F3n-1d, supersampled) at 640×360 (×2) and 320×180 (×4). You decide. |

**What the arithmetic allows.** The meadow should use about 10 existing modules (below). With 2 new generators the
denominator is 12, so at least 9 must be unmodified: at most one existing module may change. With 3 new modules
(see the open decision), it is 13, and all 10 existing modules must be unmodified.

**Reported alongside, not counted as reuse:** any code copied from the lake's `scene.py` (in lines), and the share
of the frame's pixels drawn by reused modules.

## What the meadow needs and where it comes from

| Element | Approach | Module | Status |
| --- | --- | --- | --- |
| Sky, sun, halo | Same system, new colours and sun position; the halo is drawn in finishing | `sky` | reuse |
| Clouds | Card layers, new bands and shapes | `clouds` | reuse |
| Haze | Stepped aerial perspective | `atmosphere` | reuse |
| Distant mountains | Heightfield with new landmarks and seed; rock and snow look | `terrain` | reuse (the look is lake scene code, see below) |
| Forested hills | Heightfield plus canopy stands in clumps with clearings | `terrain`, `canopy`, `scatter` | reuse |
| Scattered pines | Pine generator: a near framing pine, small mid-distance groups, singles on the meadow. The rim is drawn in finishing. | `pine`, `scatter`, `frame` | reuse |
| Authored shading | Palettes, sun-facing warmth | `style` | reuse |
| Meadow ground (middle distance) | Low-relief heightfield with grass palettes | `terrain` | reuse |
| Foreground ground | The bank's ground strip with grass clumps and stones, with no water behind it | `bank` | reuse, to confirm in session 1 (its far edge was designed as a waterline) |
| Winding path | A ribbon draped over the ground, narrowing with perspective, worn edges; role `bank` (soil) | `landscape/path.py` | **new** |
| Wildflowers | Small heads in drifts (clustered noise density), a few colours, thicker near the camera; role `grass`, written to the accent AOV so finishing protects them and gives them their own palette | `assets/wildflowers.py` | **new** |
| Water | Not used | — | — |

Possible third generator, only if `bank` and `terrain` cannot carry the meadow ground: a ground-cover generator.
Using it would mean every existing module must stay unmodified to meet target 1.

## Open decision: the looks in the lake's scene file

About 150 of the lake `scene.py`'s 262 lines are not composition but reusable looks and placement:
- the far-range rock and snow material;
- the hills material;
- the ground and grass materials;
- the pine variant pool and row placement;
- the canopy placement.

The meadow needs most of them. Two ways to get them:

- **A. Promote them (recommended).** At the start of session 1, move them into one new library module,
  `blender/environment/looks.py`, and check the lake stays pixel-identical with `verify`. The lake's `scene.py` shrinks
  to composition. For honest counting, `looks.py` counts as a new module in target 1 (not reused), which makes the
  denominator 13: all 10 existing modules must stay unmodified, and the reserve ground-cover generator is ruled out.
- **B. Copy them into the meadow's `scene.py`.** The library stays untouched and the metrics are easier, but the copy
  is reuse by copy-paste: it does not test the question Phase 2 is asking. The copied lines would be reported.

## Composition

- **Time:** summer morning, sun low on the left (similar to the lake, so the rim, the halo and the sun warmth carry
  over).
- **Camera and seed:** eye at about 1.6 m, horizon at about 0.42 of the frame. A new scene seed, so nothing is
  inherited by accident.
- **Path:** enters at the bottom, left of centre, makes an S-curve through the meadow, and disappears into a gap
  between the hills, right of centre.
- **Distance:** a snowy two-peak massif behind forested hills on both sides, with the meadow opening in the middle.
- **Pines:** one near framing pine on the right, small groups in the middle distance, singles on the meadow.
- **Foreground:** wildflower drifts thickest near the camera, grass clumps, and a few stones beside the path.

## Sessions

1. **Setup and blockout.** Scene folder and recipe. The looks module (if A), with `verify` on the lake. The meadow
   scene from the reused modules, and the first path generator. Preview builds. Review stop: blockout sheet.
2. **First candidate.** The wildflowers generator, the foreground ground, palettes, and a finishing preset
   (configuration). Passes and finish. Review stop: candidate sheet beside the lake.
3. **Polish to the gate.** The meadow's `expected.json` and `verify`, and the metrics report. If the still is not
   accepted at the end of this session, target 4 is missed.

Every review stop records the lake `verify` result and `git diff --stat 9615df8 -- blender lib`.

## Already checked (planning session)

- **Finishing without water:** grade, palette snapping, the sky and water palettes, cleanup, `sun_halo` and `rim`
  all run on a frame with no water pixels.
- **Roles:** `lib/finish.py` hard-codes its list of flat roles, so a new role would be a finishing change. The path
  therefore uses `bank` and the flowers use `grass` plus the accent AOV; `lib/roles.py` stays unchanged.
- **verify:** `lib/verify.py` requires a water-streak range in `expected.json`. A meadow `expected.json` needs that
  check made optional, a small, already anticipated shared tooling change (target 3).
- **Review sheets:** `lib/compare.py` assumes the lake's WebGL reference, so the gate sheet is built with
  `lib/build.labelled`, as the 1D sheets were.

## Deferred until after Phase 2

- **Lumpy sun core:** the sun core looks slightly lumpy inside the halo. Fixing it is a finishing change, so it waits
  until Phase 2 is measured.
