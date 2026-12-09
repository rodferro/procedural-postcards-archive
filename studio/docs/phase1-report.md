# Phase 1 report: the mountain lake still

**Goal:** recreate the Procedural Postcards mountain lake (seed 1187, a summer morning) as a still. It is built in
Blender from reusable procedural assets, with a separate pixel-art finishing stage, and compared with the WebGL
original.

**Status:** complete through milestone 1D. The WebGL implementation is untouched.

## Milestones

| Milestone | Outcome |
| --- | --- |
| 1A, foundation | Headless pinned Blender, build manifests, named random streams, component signatures and semantic roles. Generators for the pine, terrain, bank, water, sky, clouds and atmosphere. A composition matched to the reference. |
| 1A.1, refinement | Mountain landmarks (ridges, skew, lean), a hill forest of silhouette pines with clearings, slimmer framing pines, perspective-correct water bands, horizon glow, grass tufts. |
| 1A.2, stylisation | Authored banded shading in Cycles (emissive ramps driven by an art light, a light bake from a smoothed heightfield), stepped haze, regional palettes, canopy stands. EEVEE (Shader to RGB) and pass-based banding were studied and rejected. |
| 1B, finishing | Passes from one scene build (native and supersampled), host-side finishing presets F0–F3n, a restored rim (the material fix below). F3n on supersampled input was approved. |
| 1C, closure | Code review and cleanup, regression checks, `verify`, `export`, unit tests, this documentation. |
| 1D, atmosphere | Sun light (a small stepped halo, a glitter path on the water, warm sun-facing surfaces), a stepped and richer sky, a thinner bank with stones and grass clumps, a continuous rim on the near pines. Preset F3n-1d on supersampled input was approved. |

## Decisions

- **Presets:** F3n-1d (F3n plus the 1D finishing steps) is the default. F0–F3n remain as comparison controls; F3n
  was the approved preset at 1B and 1C.
- **Input:** supersampled rendering (1280×720) followed by role-aware reduction is preferred over native rendering.
- **Sizes:** 320×180 and 640×360 are both supported. 640×360 is the provisional default for export, enlarged ×4 to
  2560×1440.
- **Rendering engine:** Cycles with authored emissive shading.
  - EEVEE was rejected: dense foliage collapsed to one tone, real shadows could not be art-directed, and reflections
    were smeared, needing screen-space tracing because the planar probe did not work in 5.3. Its results would also
    depend on the GPU.
  - The EEVEE study code was removed in 1C.

## Verification (1D)

Run with `studio.py verify --build-id NAME`; the results are in `builds/mountain-lake/verify-NAME/report.json`.

| Check | Result |
| --- | --- |
| 1A, 1A.1, 1A.2, 1C baselines rebuilt from `history/` | Pixel-identical to the original milestone renders (the 1C baseline is its preview; the approved 1C finish hashes are in `expected.json` at commit d3ded3f) |
| Approved output (passes from `recipe.json`, all presets) | All 24 finished images (F0–F3n and F3n-1d) pixel-identical to the approved 1D set, which matches the reviewed build |
| Sun glitter present | 49 / 372 / 1718 px at native 320 / native 640 / 1280 supersampled (minimums 25 / 180 / 850) |
| Finishing rim present | 609 px (F3n-1d ss 640) and 288 px (ss 320), minimums 300 and 140. 1C checked render-side rim accents (12 / 109 / 572 px); the 1D recipe has none. |
| Water streaks present | 5.5–6.0% of the water at every size (allowed band 2–15%) |
| Geometry across resolutions | Signature unchanged across all renders in a passes build; preview and passes builds identical in geometry and placement for all 10 components; native role masks agree with reduced supersampled ones on 98.4% (320) and 98.6% (640) of pixels, the rest being edge pixels |
| Palette locality | The grade changed 0 pixels outside its green hue window. The changes it makes are in hills, forest, framing pines, the bank's olive moss, grass, and the green reflections in the water (intended, so reflections match vegetation). Sky and clouds: 0; mountains: 0 at 320, 2 px at 640 (inside the window). |
| Disabled-effect warnings | Approved recipe: none. History: 1A.1 warns that its water streaks never fire; 1A.2 warns that its rim never fires. These are the bugs found in 1B, now caught automatically. |
| Unit tests | 18 tests, under 1 s, no Blender needed |
| Finishing determinism | Repeat finishes are byte-identical |

The hashes hold for Blender 5.3.0 (02f0899d78e3) on macOS arm64, rendering on the CPU. Another platform or Blender
build may differ in the last bits; `expected.json` records the platform.

## Material adjustments made during 1B

The approved recipe is 1A.2 plus these opt-in changes. `history/1a2-recipe.json` keeps the 1A.2 baseline as it was.

- **Rim highlight** (`style.rim`):
  - In 1A.2 the break gate (`1 - break_cover` = 0.75) sat above the noise range, so the rim never fired.
  - `break_threshold`, `azimuth_deg` and `min_z` now light a few upper-left branch tips on all three pines.
- **Water streaks**: `water.streak_threshold` was added in 1A.2 for the same reason; `1 - streak_cover` never fired.
- **Emission sampling**: `passes.emission_sampling: "NONE"` speeds up the pass renders; it was measured to remove
  only noise, not light.

## Atmosphere pass (1D)

The approved recipe is now 1C plus these opt-in changes. `history/1c-recipe.json` keeps the 1C state.

- **Sun position:** moved from azimuth −27°, elevation 5° to −15.5°, 9.5°, into the gap between the left pines and
  the main peak, so that the glitter path below it is not hidden behind the framing pines. This is a deliberate
  composition change.
- **Sun light:**
  - The halo is drawn in finishing (`sun_halo`): a pale-yellow core and two lighter sky blues, with clustered,
    irregular edges. Two render-side halos were tried first; the 10-colour sky palette collapsed their
    cream-over-blue blend into a pale grey disc that read as a moon. The wide render glow is now pale blue.
  - The glitter path is made of emissive sparkle dashes on the water (the `glint` AOV, protected like accents). The
    sun lamp is hidden from glossy rays, because its specular reflection made a smooth column that finishing
    flattened into a solid bar.
  - Sun-facing surfaces near the sun are warmer, in flat steps of sun proximity (`style.sun_warm`, the haze's
    `sun_glow`). On the main peak only the rock is warmed, so the snowcap stays crisp. The warmth is kept subtle:
    stronger settings turned the hills olive and drew a hard boundary where the warm zone ends.
- **Sky:** a deeper zenith, 10 sky colours instead of 8, and `edge_warp`, which breaks long smooth sky and cloud
  contours into stepped, clustered pixel edges.
- **Bank:** the water's edge moved from 34 to 31 m from the camera (about 25% thinner), with grass clumps and faceted
  stones (new role `rock`), more of them near the water.
- **Rim:** the render-side rim (scattered gold specks) is off. Finishing draws a continuous 1 px rim on the sun side
  of the near pines, in two tones by distance from the sun, with brighter branch tips.

## Rendering costs

The machine is an Apple M5 (10 cores); Cycles runs on the CPU with 8 threads.

| Stage | Time |
| --- | --- |
| Scene construction | about 1–1.5 s |
| Preview build (64 samples, 640 and 320) | about 17 s (render 640: about 9 s, 320: about 3 s) |
| Passes build (native 320, native 640, 1280×720 at 16 samples) | about 28–31 s in total at 1C (renders: 2.9 / 7.4 / 11.3 s); about 35 s for 1D |
| Finishing, one preset at one size | 0.2–1.2 s (host NumPy) |
| Finishing, all presets × sources × sizes (24 images) | about 12–15 s |
| Full `verify` (4 baselines, passes, finish, preview, checks) | 2–3.5 min at 1C; 1D adds a fourth baseline (about 20 s idle). The 1D run took about 14 min with other Blender jobs loading the machine |

**Sizes**: `scene.blend` is about 13 MB, the passes are about 37 MB per build (EXR plus npz), and a finish folder
is about 3 MB.

The canopy-stand forest has 458 stands and about 10k triangles, against 23.6k trees and 1.75M triangles for the
1A.1 forest. That reduced the `.blend` from 62 MB to 14 MB and more than halved the render time.

## Limitations

- **One scene.** Every generator, preset and check has been exercised on the mountain lake only.
- **One frame.** There is no animation, and nothing yet checks temporal stability (for example, whether finishing
  flickers across frames).
- **Platform-bound reproduction.** Pixel hashes are bound to the pinned Blender build and the platform.
- **Mountain-lake review tooling.** The review sheets (`compare`) assume this scene's WebGL reference and its 320/640
  layout.
- **Specific asset assumptions.** Canopy stands are sized in pixels at a 320 px reference width, and trunk detection
  in the foliage material relies on the pine generator's vertex colours.
- **Rough noise threshold.** The 0.3–0.7 range is an empirical rule of thumb for Blender's Noise Texture at the detail
  levels used, not a guaranteed bound.
- **Fixed lighting.** Finishing palettes are recovered from the render, so a different lighting or season needs only
  new passes. The grade's green window and the role-based adjustments, though, were tuned for this palette.

## Unresolved artistic issues

The WebGL original is still more atmospheric. Specifically:

- **Mountains:**
  - The snow cap has low contrast against the pale sky (improved in 1D by the deeper zenith).
  - The mountain's faces read as flat planes rather than a natural rock structure.
- **Forest:**
  - The canopy keeps a fine, busy texture at 320, especially from supersampled input.
  - The right framing pine reads slightly greener than the left pair.
- **Water:**
  - The reflected trees lose vertical detail to the horizontal water treatment.
  - The highlights are weaker than the reference's.
- **Bank:** soil and moss clusters are still somewhat busy; the 1D stones are small at this distance (3–6 px at 640).
- **Atmosphere:** god rays are still deferred. 1D added sun light and warmth, but the warmth stays subtle and local.
- **Clouds:** the shapes are less expressive than the reference's.

## Backlog (not in scope)

- More expressive procedural cloud shapes.
- God rays, and stronger atmospheric warmth without the hard zone boundary seen in 1D.
- Stronger water highlights and surface definition.
- More natural mountain-face abstraction.
- Reusable grass, rock and ground-cover assets.
- Improved foreground composition.
- Optional localized sky dithering.
- Additional lighting and seasonal presets.
- Minimal animation, deferred until asset reuse has been demonstrated.

## Conclusion

**What Phase 1 demonstrated:**

- **Reproducibility.** A procedural Blender pipeline can produce a finished pixel-art still from code alone, with no
  downloaded or painted assets. The output reproduces bit for bit, and every milestone state can be rebuilt.
- **Authored look.** Authored emissive shading combined with physically rendered water gives deliberate tonal regions
  while keeping coherent reflections.
- **Independent finishing.** Pixel-art finishing can run independently of rendering, deterministically, from saved
  passes with semantic masks. It reaches about 95 colours without global dithering, protects small accents, and keeps
  reflections consistent with what they reflect.
- **Same scene at every size.** One scene build serves both target resolutions; native and supersampled input can be
  compared like for like.
- **Representations.** Generators can offer more than one representation of the same asset: a full pine, a
  silhouette pine, and canopy stands for distant forest.
- **Silent failures.** The regression checks catch the class of silent failure found in this phase: an effect
  disabled by an out-of-range threshold.

**What Phase 1 has not validated:**

- **Productivity.** The architecture's productivity benefit is unproven. The assets are reusable in form (parametric
  generators with no scene values, independent streams, roles), but none has yet been reused. Whether a second,
  independent scene is substantially cheaper to make than the first is the open question Phase 2 should answer.
- **Generality.** The finishing presets, the grade's hue window, and the check thresholds have been tuned on one image.
- **Atmosphere.** 1D closed much of the gap (sun light, glitter, stepped sky, rim), but god rays and the reference's
  overall warmth are still missing.
- **Animation.** Temporal behaviour (animation, finishing stability across frames) is untested.
- **Other platforms.** Reproduction on other platforms or Blender builds is untested.
