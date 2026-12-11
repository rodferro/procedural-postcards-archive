# Phase 3 log

## Part A: finishing cleanup (session 1, 2026-12-10)

### A1. Data-driven finishing roles

**Where the roles were hard-coded.** More places than `FLAT`:
- `reduce` (sky and water take the block mean);
- `grade` (`tree_near`);
- `cleanup` (`water`, `bank`);
- `rim` (`tree_near`, `trunk`);
- `verify.py` (`water`, `tree_near`).

**What changed:**
- **`lib/roles.py`:** `table(extra)` merges a recipe's extra roles into the base table. Roles 0–10 keep their
  numbers, and an extra role may not reuse a name or a number.
- **Blender side:** the Blender entry point registers the recipe's roles before anything is tagged, and the passes
  manifest records the table.
- **`lib/finish.py`:** a `RoleSet` resolves the manifest's table with the scene's `_roles` declarations in
  `finish.json`. Its parts:
  - `kind` (`flat` or `continuous`);
  - `groups` (`water`, `majority`, `near`, `rim_target`, `rim_occluder`);
  - `{"as": other}`, which folds the role's pixels into another role before any step runs.

  Every step takes the `RoleSet`, and `finish.py` no longer names a role.
- **Defaults and old builds:**
  - Without `_roles`, a built-in default gives the old behaviour.
  - Preset fields that list roles accept names or numbers.
  - A declaration for a role the build doesn't have, for example an older meadow build without `path`, is skipped,
    and finishing prints a note.
- **`verify.py`:** uses the `RoleSet` for the water-streak check, the role-agreement reduction and the
  palette-locality exemption.
- **Neighbour tests:** the water and bank steps now test for neighbours "of the same role as the pixel" rather than
  "of role water/bank". For one role per group this is the same test.

**Checked:** both scenes are pixel-identical (lake 24/24, meadow 28/28 approved outputs) with the built-in default,
and again with each scene's explicit `_roles`.

**Proof that a new role needs no finishing change: the meadow path.**
1. The path generator takes a `role` parameter (default `bank`).
2. The meadow recipe declares `"roles": {"path": 11}` and gives the path `"role": "path"`.
3. A new passes build (`passes-p3a-pathrole`):
   - its `combined` pass is identical to the approved one;
   - its role pass differs only where path pixels changed from 7 to 11 (35,903 px at `ss-1280`).

Finishing it two ways, with no further edit to `finish.py`:

| Declaration | Result |
| --- | --- |
| none (a flat role of its own: its own palette, no bank majority filter) | the path finishes differently: 14,307 px of M1 at 640, 3,415 at 320 |
| `"path": {"as": "bank"}` | all 28 meadow outputs are pixel-identical to the approved ones |

**Adding a role now takes:**
1. Add it to the recipe's `roles` and tag objects with it.
2. Declare it in `finish.json` `_roles`.

### A2. Sun core

**Diagnosis.** A crop of each finishing step (`review-p3a/sun-steps-*-before.png`) shows the disc stays round
through reduction, the sky palette and `edge_warp`. The lumpiness comes from `sun_halo`'s cream core ring:
- it is jittered by ±1.5 px of noise and is close in tone to the disc, so the disc reads as a blob;
- at 640 the jitter left a thin cream stroke;
- in the meadow, where the ring is narrower than the disc's size suggests, it shows only as spikes.

**Fix.** A new step, `sun_disc`, runs after `sun_halo`:
- it draws the disc and the cream ring around it as authored concentric pixel circles;
- both share one centre, the sun's position snapped to the pixel grid;
- the diameters, in pixels at 320, are scaled with the resolution: lake 7 and 11, meadow 10 and 14 (of one parity,
  so the ring is even all round);
- they are drawn on sky pixels only, so anything in front still covers the sun;
- the export presets' halo keeps its two jittered blue rings, and the cream core ring moved out of `sun_halo` into
  `sun_disc`.

The disc colours keep the finished colour of each scene's disc (lake `#fff4d8`, meadow `#fcf3d9`).

**After review:**
- At 640 the cream ring is 1 px thinner on each side, set with `diameter_at` `{"640": n}`: lake 20, meadow 26
  instead of 22 and 28. It reads as glow rather than an outline. 320 is unchanged.
- The 640 hashes were re-pinned from `finish-p3a-sun4`
  (`review-p3a/sun-ring-thinner-640.png`; 68 and 76 px changed, all in the ring).

An intermediate attempt is not kept: a per-ring `jitter` factor plus an `over` flag. A ring centred on the exact
sub-pixel sun position was half a pixel thicker on one side.

**Enabled only in the export presets** (lake `F3n-1d`, meadow `M1`). Pixels changed against the previously approved
outputs, all within 0.075 screen heights of the sun:

| Output | Changed px | Outside the sun region |
| --- | --- | --- |
| lake F3n-1d native-320 / 640 | 60 / 135 | 0 / 0 |
| lake F3n-1d ss-320 / 640 | 38 / 138 | 0 / 0 |
| meadow M1 native-320 / 640 | 133 / 524 | 0 / 0 |
| meadow M1 ss-320 / 640 | 133 / 212 | 0 / 0 |

### Verification

- **First run** (`verify-p3a-pre`):
  - lake: baselines 1a, 1a1, 1a2 and 1c identical; 20/24 approved outputs identical;
  - meadow: 24/28 approved outputs identical;
  - in both, the only failures are the 4 sun-preset hashes; all other checks pass.
- **Re-pinning:** those 8 hashes were re-pinned from `finish-verify-p3a-pre`; the 640 ones were pinned again after the ring tweak. `verify-p3a-final2` passes for both scenes.
- **New check:** `sun_disc_min_px` (like `rim_min_px`), so the disc can't silently disappear.
- **Tests:** 23 unit tests pass. New ones:
  - the default role set equals the old constants;
  - both scenes' declarations equal the default;
  - an extra role needs no finishing code;
  - the disc and ring are symmetric and drawn on sky only.

### Code

| File | Lines (+/−) | What |
| --- | --- | --- |
| `lib/finish.py` | +113 / −36 | `RoleSet` (about 45 lines), `sun_disc` (about 25), the role set passed through every step, docstrings |
| `lib/roles.py` | +16 / −1 | `table()` |
| `lib/verify.py` | +11 / −5 | |
| `lib/build.py` | +1 | |
| `blender/run.py` | +3 | |
| `blender/landscape/path.py` | +2 / −1 | |

The lake's and meadow's scene code is unchanged.

## Part B: lake animation test

### Session B1 (2026-12-10): baseline and fix 1 (palette locking)

**Setup.** Each frame is a pure function of its index:
- `scenes/mountain-lake/animation.json` holds the motion settings;
- `lib/animate.py` computes the schedule: drift is a seeded, integrated wind; the glitter steps at 5 Hz;
- generator hooks (`util.anim_value` / `anim_add`) exist only in the new `anim` Blender mode, so stills keep their
  node graphs; `blender/anim.py` renders the frames;
- `lib/motion.py` computes the metrics and review artefacts.

**The clip.** 4 s at 30 fps (120 frames), with the clouds drifting only (2 px/s at 640), plus water ripples,
streaks and glitter. One `ss-1280` render per frame; the 15 and 10 fps candidates are every 2nd and 3rd frame.

**Frame 0 checks.**
- The frame-0 render equals the approved still's `ss-1280` render (display image, roles, accents).
- The finished frame 0 equals the approved F3n-1d hashes at 320 and 640, both unlocked and locked.

**Results**, in changes and flickers per 1000 region px per second, at 640 and 30 fps:

| Region | Baseline changes | Baseline flicker | Locked changes | Locked flicker | Locked explained |
| --- | --- | --- | --- | --- | --- |
| static | 419 | 203 | 146 | 75 | (target 0) |
| sun | 1294 | 420 | 2.5 | 0.5 | |
| sky | 10343 | 3520 | 109 | 18 | 0.35 (0.64 any neighbour) |
| cloud | 2817 | 1141 | 833 | 336 | 0.31 (0.68) |
| water | 27240 | 1550 | 866 | 238 | 0.72 (0.82) |

- **Water categories:**
  - baseline: motion 0.3%, threshold flips 98%;
  - locked: motion 72%, threshold flips 24%, other 3.5%.
- **Static pixels ever changed** at 640: 8,523 in the baseline, 3,811 locked. Most are in hill and tree_far.

**Findings.**
1. **Per-frame palettes are the dominant source of instability.** In the baseline, the whole sky and lake recolour
   from frame to frame. Locking the palettes cuts sky changes about 100× and water changes about 30×. The sun area
   goes to almost zero.
2. **Static regions are not static in the render.** In the raw frames, hills, forest and bank pixels change by ±1
   level from frame to frame:
   - 4–6% of their pixels between consecutive frames;
   - up to 14% over 2 s.

   The cause is that Cycles' sampling noise and/or the denoiser react to what moved elsewhere in the frame.
   Finishing turns these ±1 changes into palette flips, so palettes alone can't reach zero. This is mitigation 2's
   territory (static composite, or a render-side change).
3. **Cloud edges flicker.** The flicker is along the outlines and the lit/shade boundary. Sub-pixel drift plus
   render noise makes edge pixels toggle (A-B-A), and the explained fraction is only about 0.3. Next to try:
   mitigation 3 (`edge_warp` moving with the clouds), and a check of the render noise at the edges.

**Cost** (this run shared the machine with other work, so the times are inflated):
- **Render:** median 9.3 s per frame (`ss-1280`, 16 samples); the same render took 4.4 s in a quiet passes build.
- **Finishing, both sizes:** 6.5 s per frame unlocked (per-frame k-means), 1.4 s locked.

### Session B2 (2026-12-10): stability at the source

**Render-side test.** Same 4 s clip, palettes locked to frame 0. Timings are medians on a quiet machine.

| Variant | Static px changed (640 / 320) | Water flicker /kpx/s (640) | Render s/frame | Frame 0 vs approved still (640) |
| --- | --- | --- | --- | --- |
| denoised, 16 spp (B1) | 3783 / 1282 | 238 | 9.3 (busy machine) | identical |
| (a) no denoiser, 16 spp | 229 / 33 | 267 | 6.3 | mean ΔE 0.008; 2.1% px > 0.05 |
| (b) no denoiser, 4 spp | 102 / 15 | 318 | 2.7 | mean ΔE 0.011; 3.4% |
| (b) no denoiser, 1 spp | **1 / 0** | 287 | 0.86 | mean ΔE 0.013; 6.0%: speckled water reflections |
| (c) Eevee, ray tracing, 16 samples | 341 / n.a. | 94 | 1.6 | raw render mean ΔE 0.006; 1.4% |

**Findings.**
- **The denoiser was the source of the static-region changes.** With it off, interior static pixels in the raw
  render go from 18,520 to 18 changed over 6 frames.
- **At 1 spp every static pixel of the raw render is identical over 120 frames.** There is one sample per pixel at a
  fixed seed, so nothing blends with moving content.
- **Where the remaining finished "static" changes come from:**
  - glitter accents taking over shoreline blocks (176 px at 640, now the `shore_glitter` region);
  - occlusion edges where clouds pass behind a peak (now the `occlusion` region);
  - one grass pixel at 640, beside the glitter spill.
- **Eevee:**
  - **Look:** matches closely once ray tracing is on.
  - **Roles:** it has no object-index pass, so in the anim mode materials write their object index into a `role`
    AOV, which agrees with Cycles on 98.8% of pixels.
  - **Stability:** static pixels change (341 at 640), so it is not stable.

**Fix 2: whole-pixel cloud drift, with the edge roughening following each layer.**
- **Snapping:** `snap_width` and `snap_inputs` round the cloud offsets to whole output pixels for one target width,
  so 640 and 320 are separate render series.
- **Cloud layers:** compaction records each pixel's cloud layer, from depth.
- **Following:** `edge_warp` takes a per-pixel field shift, the layer's whole-pixel drift widened by the warp reach,
  so its stepped edges travel with the cloud.

Results, 1 spp, at 30 fps:

| Variant | Sky (changes / flicker) | Cloud (changes / flicker) | Cloud explained |
| --- | --- | --- | --- |
| 640 unsnapped | 84 / 8 | 188 / 25 | 0.43 |
| 640 snapped | 45 / 0 | 104 / 0 | 0.76 |
| 640 snapped, warp follows | 51 / 0 | 133 / 0 | 0.97 |
| 320 unsnapped | 99 / 23 | 228 / 73 | 0.36 |
| 320 snapped, warp follows | 39 / 0 | 102 / 0 | 0.95 |

Sky and cloud flicker is zero at every rate. The clouds move as rigid shapes (0.97 of changes explained by the
drift).

**Remaining:** all flicker is in the water (287 per kpx/s at 640). It is densest in the far band, where the ripple
rows are thinner than a pixel. Threshold flips are 22% of water changes.

**10-minute episode cost** (render plus locked finishing of both sizes, per frame):

| Render | Per frame | 30 fps | 15 fps | 10 fps |
| --- | --- | --- | --- | --- |
| denoised, 16 spp | 10.7 s | 54 h | 27 h | 18 h |
| no denoiser, 16 spp | 7.5 s | 38 h | 19 h | 12.5 h |
| no denoiser, 4 spp | 4.3 s | 21 h | 11 h | 7 h |
| no denoiser, 1 spp | 1.6 s | 8 h | 4 h | 2.7 h |
| Eevee | 2.4 s | 12 h | 6 h | 4 h |

Finishing only the chosen output size would save about a third of the finishing time.

**Not needed:** the frame-0 static reuse (fix 3). 1 spp gets static regions to 0 at 320 and to 1 px at 640.
