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
