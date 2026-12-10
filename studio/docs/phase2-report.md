# Phase 2 report: an alpine meadow from the existing library

**Question:** is a second, independent scene substantially cheaper to make than the first, because the Phase 1
library is reusable?

**Baseline:** `9615df8` (Phase 1 approved). The targets were committed in `67581ba` before any work. The
session-by-session record is in [phase2-log.md](phase2-log.md).

**Result:** all four measurable targets were met. The quality gate is your call, on
`builds/alpine-meadow/review-s3/gate-vs-lake.png`.

## Targets

| # | Target | Result | Met |
| --- | --- | --- | --- |
| 1 | ≥ 70% of the assets used reused unmodified | 10 of 13 = **77%**. Unmodified: `pine`, `canopy`, `terrain`, `bank`, `sky`, `clouds`, `atmosphere`, `style`, `scatter`, `frame`. New: `looks` (promoted from the lake, counted as new), `path`, `wildflowers`. | yes |
| 2 | ≤ 3 new generators | **2** (`path`, `wildflowers`), plus the `looks` module | yes |
| 3 | No finishing-code changes; only minor shared rendering-code changes | `lib/finish.py`: **0 lines**. `lib/roles.py`, `util`, `noise`, `runtime`, `passes`, `run`, `signature`: 0. Two tooling changes: `lib/build.py` (8 lines: preview sheet without a WebGL reference) and `lib/verify.py` (1 line: water-streak check optional). | yes |
| 4 | First acceptable still within 3 sessions | **3 sessions** used: blockout, candidate, polish to the gate | yes, if the still passes the gate |
| 5 | Quality gate: a still you would publish, beside the approved lake | pending your judgement | — |

## What had to change, and why

- **The lake's looks lived in its scene file.** About 165 of the lake `scene.py`'s 262 lines were reusable materials
  and placement, not composition. They were moved unchanged into `blender/environment/looks.py`, with the lake
  pixel-identical under `verify`. `looks.py` was then extended with optional parameters only (pine `vary`,
  `value_patches`, `breakup`, `near_shade`), so the lake still renders identically.
- **No generator for a path or for flowers.** These are the two new generators:
  - `path`: 232 lines. It drapes over any ground by ray casting, so `bank` and `terrain` stayed untouched.
  - `wildflowers`: 99 lines. It places drifts with `scatter.area` and writes the accent AOV.
- **About 15 lines copied between library modules.** The rock mesh went from `bank._stones` into `path`, because
  sharing it would have meant changing `bank.py`. If more scenes need stones, it should become a small shared rock
  generator.
- **Two tooling assumptions.** The preview sheet required a WebGL reference, and `verify` required a water-streak
  range. Both were made optional (9 lines in total).
- **Workarounds inside the rules:**
  - The meadow's look needed finishing configuration: its own preset `M1` (a less olive grade, a 6-colour accent
    palette).
  - The path uses the existing `bank` role, and the flowers use `grass` plus the accent AOV, because no new role
    could be added without a finishing change.

## Code size

| | Lake | Meadow |
| --- | --- | --- |
| Scene-specific code (`scene.py`) | 97 lines (262 before the looks moved out) | 99 lines |
| Recipe | 1D recipe | new recipe, palettes started from the lake's |
| New library code written for the scene | — (Phase 1 built the library) | 568 lines: `looks.py` 237 (about 165 moved, 70 added), `path.py` 232, `wildflowers.py` 99 |

**Pixel share:** at least 86% of the meadow frame is geometry from unmodified Phase 1 generators: sky, clouds,
mountains, hills and meadow terrain, and all the trees. This lower bound counts the bank, grass and rock roles
(path, flowers, foreground) as new. The materials all go through `looks.py`.

## Cost

- **Sessions:** three, against a Phase 1 that ran four milestones (1A–1D) with many more review rounds.
- **Renders:** 8 preview builds and 12 passes builds, each about 35–60 s, and `verify` about 80 s per scene on an
  idle machine.
- **Where the time went:** mostly art direction in the recipe (the composition, value structure, flowers and
  meadow tones), not engine work.

## Limitations for future scenes

- **Hard-coded finishing roles.** `lib/finish.py` lists its flat roles (`FLAT`), and its cleanup and rim steps refer
  to specific roles (`water`, `bank`, `tree_near`). A scene that needs a new semantic class (a path, flowers, snow,
  buildings) must either reuse an existing role, as the meadow did, or change the finishing code. The finishing
  code should read its role lists from the preset or from `roles.py`.
- **Looks are tuned through recipe values only.** The meadow needed new optional controls in `looks.py`. Each scene
  will probably add a few more; they need to stay optional so earlier scenes keep reproducing.
- **The ground strip is a water-edge generator.** `bank` worked as a foreground strip only because its far edge
  could be hidden behind the meadow terrain. A general ground-cover generator would remove the seam workarounds.
- **The sun core** still reads slightly lumpy inside the halo (deferred finishing issue).
- **The rim** on the meadow's near pine is short, because the sun is high and central; this was accepted.

## Conclusion

**The gate was passed at session 3.** The user judged the meadow publishable beside the approved lake frame. All five
targets are met.

The library carried a different composition with the finishing code unchanged and no existing asset module
modified. Most of the second scene's cost was art direction, two small generators, and promoting the lake's looks
into a shared module. The approach holds for Postcards.

**Main architectural finding:** the finishing roles are hard-coded (see Limitations). The meadow got around this by
reusing `bank` and `grass`, but the next scene that needs a genuinely new role would force a change to finishing
code. Make the roles data-driven before or as part of the next phase.

**Deferred nits.** Accepted for the gate, left for later:

- the near path is too wide at the bottom of the frame;
- the far flower drifts flatten into horizontal streaks;
- the sun core looks slightly lumpy (carried over from Phase 1);
- the near pine's rim light is short.
