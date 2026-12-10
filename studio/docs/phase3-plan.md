# Phase 3 plan: finishing cleanup, then a lake animation test

Branch `studio-phase3`, cut from `studio-phase2` (`ed865f5`). Part A comes first: it leaves the finishing code in a
state that Part B can build on. Nothing here touches the WebGL app.

## Part A: finishing cleanup (budget: 1 session)

### A1. Data-driven finishing roles

**What is hard-coded today**, all in `lib/finish.py` unless noted:

| Where | Hard-coded |
| --- | --- |
| `FLAT = [1, 2, 3, 4, 5, 7, 8, 9, 10]` | which roles get a snapped palette (`role_palettes`, `snap`) and the default `singleton_roles` |
| `reduce(continuous=(0, 6))`, `range(len(ROLES))` | sky and water take the block mean; the role count is fixed |
| `grade` | `tree_near` gets `near_value` / `near_chroma` |
| `cleanup` | `water_horizontal` and `water_hmode` act on `water`; `bank_majority` acts on `bank` |
| `rim` | rim pixels are `tree_near`; `tree_near` and `trunk` occlude |
| `lib/roles.py` | names and numbers of the 11 roles, shared with Blender (`util.py` tags objects) |
| `lib/verify.py` | the water-streak check and the palette-locality exemption use `water` and `tree_near` by name |

**Design.**
- **Role table in the passes manifest.** `lib/roles.py` stays the base table, so roles 0–10 keep their numbers and no
  existing pass changes. A recipe may add roles (`"roles": {"path": 11}`); Blender tags objects from the merged table,
  and the passes manifest records it. Finishing reads role names and numbers from the manifest, never from the module.
- **Role behaviour in `finish.json`.** A new top-level `_roles` block, shared by the scene's presets:

  ```json
  "_roles": {
    "sky":       {"kind": "continuous"},
    "water":     {"kind": "continuous", "groups": ["water"]},
    "bank":      {"kind": "flat", "groups": ["majority"]},
    "tree_near": {"kind": "flat", "groups": ["near", "rim_target", "rim_occluder"]},
    "trunk":     {"kind": "flat", "groups": ["rim_occluder"]},
    "...":       {"kind": "flat"}
  }
  ```

  - `kind` replaces `FLAT` and `continuous=(0, 6)`.
  - Named `groups` replace each hard-coded role in grade, cleanup and rim. Cleanup and rim steps take a group name,
    which defaults to the current one, so existing presets don't change.
  - Presets may name roles instead of using numbers (`small_clusters.roles: ["hill", "tree_far", ...]`); numbers
    keep working.
- **No declaration falls back to today's behaviour.** A scene without `_roles` gets a built-in default equal to
  today's behaviour. That way historical finish builds still reproduce. The lake and meadow still get explicit
  declarations, so the behaviour is visible in each scene.
- **Proof: a new role with no finishing change.** I'll give the meadow path its own `path` role, declared to behave
  like `bank`, and show:
  - the meadow's finished pixels are unchanged;
  - `finish.py` needed no edit to accept the new role.

  If that holds, the answer to "how would a new role be added" is: one line in the recipe and one in `finish.json`.

### A2. Sun core

**Likely cause.** At 1.6° the disc is about 8 px across at 320, and its edge passes through several steps:
- the render filter (1.5 px);
- block-mean reduction from `ss-1280`;
- the sky's 10-colour k-means;
- `sun_halo`'s cream core ring, whose edge is jittered by ±1.5 px of noise.

Each step can move a few edge pixels, which together make it lumpy. I'll confirm this with a crop of each step's
output before changing anything.

**Fix.** A new finishing step, `sun_disc`, runs after `sun_halo`:
- it stamps an authored pixel circle (one integer mask per diameter, so it is symmetric and the same every time) in
  the recipe's disc colour;
- it is centred on `sun_screen` rounded to the pixel grid;
- its diameter in output pixels is set per resolution, so it reads as round at both 320 and 640;
- the halo's core ring stays, just outside the disc.

The step is turned on only in the two export presets (lake `F3n-1d`, meadow `M1`). That keeps every other preset's
hashes. It adds one function of about 20 lines to `finish.py`.

### Part A gate

- **Lake and meadow verify:**
  - every preset except `F3n-1d` / `M1` is pixel-identical;
  - in those two, the only changed pixels lie inside the sun's circle (a box of the halo's outer radius around
    `sun_screen`), and a new check reports the count.
- **Re-pinning:** I'll re-pin those hashes after you look at a sun crop sheet (320 and 640, ×8, before and after).
- **Tests:** unit tests pass. New tests cover:
  - the default declaration equals the old constants;
  - a declared extra role passes through finishing;
  - the sun stamp is symmetric.
- **Report:** lines changed in `finish.py`, `verify.py` and `roles.py`, and the steps to add a new role.

## Part B: lake animation test (budget: 2–3 sessions)

The question: **does Blender plus finishing produce pixel art that is stable over time?** This is a test, not an
episode.

**Scope:**
- the approved lake, with a fixed camera;
- a 20 s clip;
- only the cloud drift, water ripple/shimmer and the glitter path move;
- no trees, wind response, time of day or audio.

### B1. How motion is driven

- **Frame index is the only input.** `offsets(i)` is a pure function of the frame index, the recipe seed and the
  recipe's `animation` block. It returns every animated parameter for frame `i`. Re-rendering frame `i` alone must
  give the same pixels as rendering it in sequence (verify checks a mid-clip frame in isolation).
- **Integrated drift, never time × speed (as in the WebGL app).**
  - A seeded wind series is defined at 10 Hz from smooth value noise.
  - Drift is its running sum, `drift[k] = Σ wind·dt`, precomputed as a table, which is itself a pure function of the
    seed. Frame `i` reads `drift(t_i)` by interpolation.
  - Offsets are wrapped modulo a period that is a whole number of noise cells, so long clips keep small noise inputs
    (the hard-won lesson from WebGL phones applies to Cycles' float noise as well).
- **What each animated parameter moves.** All of these exist in the shaders today as constant offsets. Frame 0 uses
  offsets of exactly 0, so **frame 0 must equal the approved still**, a strong built-in check.
  - **Clouds:** the `Mapping` location of each layer's density noise. x moves by drift, the layers at different
    rates for parallax. **Drift only at first.** Slow shape change comes afterwards as a separate, measured step:
    z moves slowly, which slices through the 3D noise, so the clouds change shape without a 4D noise (switching to
    4D would change the still). It is kept only if it reads as alive, not boiling, and its metrics are reported
    beside the drift-only clip.
  - **Water ripples:** the band noise offsets (`off` in `_band_normal`). A slow phase on the ripple rows and a small
    x flow; the streaks move more slowly than the ripples.
  - **Glitter:** the sparkle noise offset (`off` in `_glitter`), changed in steps at its own rate (below).
- **How Blender is driven.** Blender builds the scene once. For each frame it sets the parameters on named node
  inputs and renders. The scene signature check already used by passes builds is extended: between frames, only the
  declared animated inputs may change. A new `animation` build mode writes per-frame `.npz` passes and a manifest
  listing each frame's offsets and hashes.

### B2. Frame rate

I'll decide this from the session-1 test, not in advance, but here is the reasoning and my expectation.

- **Output container:** 30 fps, matching the WebGL episodes and their YouTube encoding.
- **Motion rates:** test 30, 15 and 10 fps held. Only rates that divide 30 hold evenly, so 12 fps would judder in a
  30 fps file (2-3-2-3 frame cadence) and is excluded. A held frame is rendered once, so 15 fps halves the cost and
  10 fps cuts it to a third.
- **What I expect:**
  - Cloud drift is slow: well under 1 px per frame at 640 at 30 fps. At 30 fps most frames are identical or differ
    by single-pixel edge steps, which can read as crawling. At 10–15 fps those steps come in whole-pixel jumps,
    which is closer to how hand-made pixel art animates. The cloud drift speed will be set in px per second so its
    steps land on whole pixels.
  - Glitter wants its own slower rate (about 5–7.5 fps, held every 4–6 frames). At 30 fps a threshold-noise sparkle
    field would look like static.
- **Recommendation rule:** pick the lowest rate whose motion still reads as smooth on review and whose flicker
  metric is at or below the 30 fps one. The report justifies the choice with both.

### B3. Where temporal coherence can break in finishing, and mitigations

The finishing code was designed for stills. Several steps are global or threshold-based. Ordered by expected
severity:

| # | Risk | Why it breaks over time | Mitigation |
| --- | --- | --- | --- |
| 1 | **Per-frame palettes** | `quantize_role` runs k-means on each frame's own sky and water pixels, and `role_palettes` on the supersampled frame. A cloud moving shifts the palette, so *every* sky/water pixel near a boundary can change colour: global flicker. | **Lock palettes:** compute once from a set of sample frames spread through the clip (a pure function of the clip, not of the frame) and pass them into each frame's finish. This is the main finishing change. |
| 2 | **Static regions touched by a global step** | Static roles are finished with the same frozen inputs, but render noise or the denoiser could differ slightly where its neighbourhood moved (OIDN has a wide receptive field), flipping pixels near a quantise threshold. | Measure first. If static pixels change, the fallback is a **static-layer composite**: static roles come from frame 0's finished image, guaranteed zero change. The denoiser is also tested off. |
| 3 | **`edge_warp` in screen space** | The offset field is fixed to the screen, so a cloud edge moving through it is re-warped differently each frame: its outline wobbles instead of translating. | Shift the warp field for `cloud` pixels by the layer's drift, in whole output pixels, so the stepped edge travels with the cloud. Sky gradient edges keep a static field. |
| 4 | **Quantise thresholds** | Slowly changing colour (cloud shading, ripple phase) crosses a palette midpoint and pixels near it toggle. No dither is used (`dither_width` 0), which helps. | Frame-local hysteresis isn't possible without state. Instead: whole-pixel motion steps (B2), fewer and wider-spaced palette steps in moving regions, and the `keep_err` setting reviewed against the flicker metric. |
| 5 | **Cleanup** | `singletons`, `small_clusters` and `water_hmode` are local (3×3, 5-wide) and deterministic, but a moving speck can be removed on one frame and kept on the next, which blinks. | Count it in the flicker metric by region. If it dominates, run cleanup on moving roles with a lower threshold, or run it before palette assignment. |
| 6 | **Rim and halo** | Trees and sun are fixed, so these should be static; only a cloud passing behind the halo could change the halo's `L <` test. | Expect zero change. Verify it in the static-region metric (halo pixels counted as their own region). |
| 7 | **Reflections** | Cloud reflections move on the water, which is correct, but the reflections are mean-reduced and then cleaned with the horizontal mode filter, which can shimmer. | Measured as "water, outside glitter" in the flicker metric. Same mitigations as 4 and 5. |

**Expected size:** about 40–80 lines in `finish.py`, mostly mitigation 1 (palettes passed in) plus 3 (a warp drift
argument). Each change is off by default, so the still presets stay pixel-identical. The report counts it exactly.

### B4. Metrics (computed automatically by a new `lib/motion.py`)

Regions come from the frame-0 role map, plus a glitter mask (the union of the `glint` AOV over the clip) and a halo
mask. Static regions are mountain, hill, tree_far, tree_near, trunk, bank, grass and rock. Moving regions are sky,
cloud and water.

- **Static-region stability.** For each pixel, the number of frames on which it changes. The target is **0 in every
  static region**. This is a hard check in verify.
- **Flicker**, outside glitter. A pixel *flickers* at frame `t` if it changes at `t` and returns to its previous
  colour within 1 or 2 frames (A→B→A, A→B→B→A). Reported:
  - per region and per frame (a series);
  - as a clip total;
  - normalised as flickers per 1000 region pixels per second.
- **Cluster stability: a motion-compensated proxy.** The drift of each moving layer is known exactly from `offsets(i)`,
  so for every changed pixel I test whether the change is explained by motion: does its new colour match the previous
  frame at the position shifted back by the layer's displacement (±1 px tolerance)? Reported:
  - **explained fraction**: explained changes / all changes, per region;
  - **component size**: the median 4-connected size of the unexplained changes.

  Movement scores high on the first; noise scores low on the first and has tiny components. Water uses its flow
  vector, with streaks and ripples tested separately.
- **Water: threshold flips vs motion.** In the water, each change falls into one of three groups, reported
  separately:
  - **motion-matched:** explained by the flow, as above;
  - **threshold flips:** unexplained changes where the pixel's unquantised colour lies near the midpoint between two
    palette colours and moves only slightly across it (it would round the other way with a small nudge);
  - **other:** the rest.

  The threshold flips are the residual noise that only state carried between frames (hysteresis) could remove. Their
  size says whether such a step would be worth its cost in reproducibility.
- **Render cost.** Recorded per frame:
  - Blender seconds per frame (`ss-1280` only, the export source; the native renders aren't needed);
  - finishing seconds per frame;
  - the time to encode the clip.

  From these, a projection for a 10-minute episode at the chosen rates (unique frames × s/frame), also with
  static-layer caching (B5).
- **Code.**
  - lines changed in `finish.py`;
  - the new modules and their line counts;
  - whether the still presets stay pixel-identical (lake and meadow verify).

**In verify.** An `animation` section in `expected.json`:
- hashes of frames 0, a mid frame and the last;
- frame 0 equals the approved still;
- the isolated re-render of the mid frame matches;
- static changes = 0;
- flicker and explained-fraction thresholds, set from the accepted test.

It runs on a short slice (2 s) by default, so verify stays affordable; the full clip can be checked with a flag.

### B5. Static-layer caching

Sky and water cover most of the frame, and the water reflects the moving clouds, so a Cycles border render saves
little. Caching is worth it on the host side:
- static roles are finished once;
- each frame finishes only the moving roles, plus a margin for the 3×3 / 5-wide cleanup neighbourhoods.

I'll measure what that saves. Blender-side savings would need render layers that hold out the static geometry. I'll
note it as a possibility and size it from the measured per-frame cost, but not build it in this phase.

### B6. Export

Output is 2560×1440 at 30 fps, built from raw RGB frames piped to ffmpeg with `scale=...:flags=neighbor`,
`libx264 -crf 16 -pix_fmt yuv420p`, the same settings `tools/render_segment.py` uses for the episodes. Both sources are rendered and measured. Neither is the default:

| Source | Scale | Notes |
| --- | --- | --- |
| **640×360** | ×4 | the resolution of the approved still and the quality gate |
| **320×180** | ×8 | the WebGL episodes' native grid, and the channel's |

**The stability metrics choose:** if 640 flickers more than 320 (normalised per region area), 320 wins. The report
gives both sets of metrics and the decision.

### Review artefacts (`builds/mountain-lake/anim-<id>/review/`)

- **Contact sheet:** one frame per second, at 640.
- **Looped MP4 and GIF crops** at ×8:
  - a cloud edge over the sky;
  - the glitter path;
  - the water under the sun;
  - a static area (bank and pines) for the zero-change check.
- **Flicker heatmaps:** per-pixel change count and flicker count over a dimmed frame 0, one image each, plus a map of
  the explained fraction.
- **Per-frame series plot:** changed and flickering pixels per region.
- **Rate comparison:** the 30 / 15 / 10 fps candidates side by side, as short crops.
- **The full clip**, plus a `motion.json` with every metric.

### Sessions

| Session | Work |
| --- | --- |
| B1 | `offsets(i)` and the animation build mode; frame 0 equals the still; determinism checks. A 4 s test at 30 / 15 / 10 fps, finished with today's finishing code. `lib/motion.py` with all metrics. This baseline shows how bad the unmitigated pipeline is. |
| B2 | Mitigations 1–3 (and 5 if the metrics point there), applied in order and each measured separately. The full 20 s clip, review artefacts, frame-rate decision. Stop for review. |
| B3 | Cloud cards (B7): build, frame-0 match, the same clip and metrics, the comparison. Then verify integration and the report with every metric and the render-cost projection. |

### B7. Addendum: cloud cards, a first 2.5D test

The wider idea: natural elements as procedural silhouettes with painted shading, on cards at real depths in the
Blender scene, while the water and ground stay 3D. The clouds are the first test; no other asset is converted.

**What exists today.** The clouds are already flat and emissive, but each layer is *one* plane 26–30 km away, and
the cloud shapes are cut out of a noise field in its shader (`blender/environment/clouds.py`). Drifting them means
sliding that field within a fixed plane.

**The card variant.**
- **One rigid card per cloud.**
  1. Find the clouds: connected components of the frame-0 cloud mask in each layer; components whose boxes overlap
     are merged.
  2. Each cloud gets its own card: a rectangle around it, plus a margin.
  3. The card runs the layer's own shader, in the card's object coordinates, pinned so that at frame 0 it samples
     exactly where the layer did. The silhouette and shading are those of the current clouds, attached to the
     object.
- **Real depths.** Each card gets its own distance within and around the layer's (a seeded spread). It is scaled,
  and its position scaled, about the camera, so its projection at frame 0 is unchanged.
- **Motion.** Drift moves the objects, never the texture, so each cloud translates rigidly. Each cloud's screen speed
  follows its depth (parallax), and its reflection in the lake follows from the geometry.
- **Frame 0 matches the approved still.** By construction it should be pixel-identical. Any differences, for
  example where a card's edge clips a cloud's soft fringe, are counted and shown. Frame 0 stays the gate for both
  variants.

**What gets compared.** The same clip at the same frame rates, through the same finishing, with:
- every B4 metric (static stability, flicker per region, explained fraction, water threshold flips);
- render and finishing seconds per frame (cards add transparent geometry);
- the code size;
- a side-by-side crop of a cloud edge and of its reflection.

Shape change (B1's z-slice step) is tested on both variants, if it survives the drift-only review.

**What to expect.** For pure drift, today's layer also translates rigidly, as long as the noise and the band shape
shift together, so the two may score close on flicker. The cards' advantages are elsewhere: per-cloud depth and
parallax, clouds that can pass each other, and per-cloud lighting. The test will show whether those are worth the
extra objects. It is also the pattern the other natural elements would follow.

**Card shading for time of day.** This is a note for later, not built now. Today the lit top is found by sampling
the density a little *above* each point: where it falls off above, the point is lit. Replacing "above" with the sun's
direction projected onto the card (a 2D vector per card, from the sun's azimuth and elevation relative to the card's
position) makes:
- the lit side, a thin rim on the sun-facing edge (like the pine rim) and the shade side follow the sun;
- the tones themselves keyed to the sky and sun colours of the time of day.

A low sun to one side lights the side edges; at dawn and dusk, cards near the sun get a backlit rim. The current
look is the special case "light straight up", so frame 0 is unchanged. The report will sketch the node change and
its parameters.

**Cost to the budget.** The card variant comes after the drift-only baseline and mitigations (B2), so B3 is no longer
a reserve: it holds the cards, the comparison and the report. The new generator,
`blender/environment/cloud_cards.py`, is counted in the code metrics.

### Risks, and what would make us stop

**Stop and report rather than push on if:**
- Static regions can't reach zero changes without the static-layer composite, *and* the composite leaves visible
  seams where moving and static regions meet.
- After mitigations 1–5, flicker outside glitter stays visible on review, or the explained fraction in clouds and
  water stays below about 0.7, so motion still reads as noise.
- Stable output needs state carried between frames (hysteresis, temporal filtering). That breaks "the frame index
  is the only input" and makes renders hard to reproduce or parallelise.
- The projected 10-minute episode at the chosen rate exceeds about 24 hours of rendering on this Mac with caching.
- Mitigations need more than about 150 lines in `finish.py`, or behaviour that can't be turned off for stills, so the
  lake and meadow presets stop being pixel-identical.

**Other risks:**
- **Cycles determinism across frames.** Same seed, same scene apart from the animated inputs. Expected to hold; the
  isolated re-render check confirms it.
- **The z-slice cloud evolution may look like boiling.** It is a separate step after drift only, and is dropped if
  it does.
- **The glitter may need a different look in motion.** A sparkle that is good in a still can be too dense once it
  changes. It's tuned from the crops, at its own rate.

### Report

`docs/phase3-report.md`, which will contain:
- the Part A gate results;
- every Part B metric, with the per-region tables and series;
- the frame-rate decision and why;
- the render cost and the 10-minute projection, with and without caching;
- the code counts;
- a verdict on whether the pipeline can carry animated episodes, and what it would take.
