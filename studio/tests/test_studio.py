"""Fast host-side tests (no Blender): python -m unittest discover -s tests -t .  (run from studio/)

The Blender-backed checks (pixel reproduction, effect coverage, geometry across resolutions) are `studio.py verify`."""
import json, unittest
from pathlib import Path
import numpy as np
from blender import noise
from lib import finish as F
from lib.streams import resolve, stream_seed

SCENE = Path(__file__).resolve().parents[1] / "scenes/mountain-lake"


def hexes(*cs):
    return np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in cs], np.uint8)[None]


class Thresholds(unittest.TestCase):
    def test_explicit_threshold_outside_noise_range_fails(self):
        with self.assertRaises(ValueError):
            noise.check_threshold(0.75, "style.rim.break_threshold")
        self.assertEqual(noise.check_threshold(0.55, "x"), 0.55)

    def test_legacy_threshold_warns(self):
        n = len(noise.WARNINGS)
        noise.check_threshold(0.82, "water (1 - streak_cover)", strict=False)
        self.assertEqual(len(noise.WARNINGS), n + 1)

    def test_approved_recipe_thresholds_in_range(self):
        for path in (SCENE / "recipe.json", SCENE / "history/1c-recipe.json"):
            r = json.loads(path.read_text())
            if "rim" in r["style"]:   # the render-side rim (1B/1C); from 1D the rim is drawn in finishing
                noise.check_threshold(r["style"]["rim"]["break_threshold"], "rim")
            noise.check_threshold(r["water"]["streak_threshold"], "streak")


class Streams(unittest.TestCase):
    def test_stable_and_independent(self):
        self.assertEqual(stream_seed(1187, "terrain.hills"), stream_seed(1187, "terrain.hills"))
        self.assertNotEqual(stream_seed(1187, "terrain.hills"), stream_seed(1187, "terrain.far_range"))
        self.assertNotEqual(stream_seed(1187, "terrain.hills"), stream_seed(1188, "terrain.hills"))

    def test_override_pins_one_stream(self):
        r = {"seeds": {"scene": 1187, "overrides": {"vegetation.shoreline": 42}}}
        self.assertEqual(resolve(r, "vegetation.shoreline"), 42)
        self.assertEqual(resolve(r, "terrain.hills"), stream_seed(1187, "terrain.hills"))


class Grade(unittest.TestCase):
    G = json.loads((SCENE / "finish.json").read_text())["F3n"]["grade"]

    def test_unrelated_colours_unchanged(self):
        # sky, cloud, rock, snow, water, sun disc, gold accent, bank soil: outside the green window
        img = hexes("#3570d2", "#86b8ef", "#eef2fa", "#5a6a8e", "#2c6079", "#fff4d8", "#d8ad5c", "#372e1f")
        out = F.grade(img, np.zeros(img.shape[:2], np.uint8), self.G)
        np.testing.assert_array_equal(out, img)

    def test_greens_muted(self):
        img = hexes("#5b8645", "#558744")
        out = F.grade(img, np.zeros(img.shape[:2], np.uint8), self.G)
        c_in = np.hypot(*F.oklab(img / 255)[..., 1:].transpose(2, 0, 1))
        c_out = np.hypot(*F.oklab(out / 255)[..., 1:].transpose(2, 0, 1))
        self.assertTrue((c_out < c_in).all())

    def test_framing_darkening_is_role_limited(self):
        img = hexes("#1a3326", "#1a3326")
        role = np.array([[F.ROLES["tree_near"], F.ROLES["tree_far"]]], np.uint8)
        out = F.grade(img, role, {**self.G, "chroma": 1.0, "hue_shift": 0.0})
        self.assertLess(int(out[0, 0].sum()), int(img[0, 0].sum()))
        np.testing.assert_array_equal(out[0, 1], img[0, 1])


class Reduce(unittest.TestCase):
    def test_flat_role_takes_mode_and_sky_takes_mean(self):
        img = np.zeros((4, 8, 3), np.uint8)
        role = np.zeros((4, 8), np.uint8)
        role[:, :4] = F.ROLES["mountain"]
        img[:, :4] = (100, 110, 130); img[0, 0] = (10, 10, 10)          # one stray edge pixel in the mountain block
        img[:, 4:] = np.linspace(0, 240, 16).reshape(4, 4, 1).astype(np.uint8)   # sky gradient
        out, r, _ = F.reduce(img, role, np.zeros((4, 8)), 4)
        np.testing.assert_array_equal(out[0, 0], (100, 110, 130))
        self.assertEqual(r[0, 0], F.ROLES["mountain"])
        self.assertTrue(abs(int(out[0, 1, 0]) - int(img[:, 4:, 0].mean())) <= 1)

    def test_accent_wins_block_it_covers(self):
        img = np.full((4, 4, 3), 30, np.uint8)
        role = np.full((4, 4), F.ROLES["tree_near"], np.uint8)
        acc = np.zeros((4, 4)); acc[:2, :2] = 1; img[:2, :2] = (216, 173, 92)
        out, _, cov = F.reduce(img, role, acc, 4, accent_cover=0.2)
        np.testing.assert_array_equal(out[0, 0], (216, 173, 92))
        self.assertAlmostEqual(cov[0, 0], 0.25)


class Cleanup(unittest.TestCase):
    def test_speck_removed_thin_line_kept(self):
        img = np.full((7, 7, 3), 50, np.uint8)
        role = np.full((7, 7), F.ROLES["tree_far"], np.uint8)
        img[1, 1] = (200, 220, 120)               # isolated speck
        img[2:6, 5] = (10, 20, 10)                 # 1-px vertical line (a trunk): 4 px long, kept
        out, st = F.cleanup(img, role, np.zeros((7, 7), bool), {"small_clusters": {"roles": [F.ROLES["tree_far"]]}})
        np.testing.assert_array_equal(out[1, 1], (50, 50, 50))
        np.testing.assert_array_equal(out[2:6, 5], img[2:6, 5])
        self.assertEqual(st["small_clusters_fixed"], 1)

    def test_protected_accent_kept(self):
        img = np.full((5, 5, 3), 50, np.uint8)
        role = np.full((5, 5), F.ROLES["tree_near"], np.uint8)
        img[2, 2] = (216, 173, 92)
        protect = np.zeros((5, 5), bool); protect[2, 2] = True
        out, _ = F.cleanup(img, role, protect, {"singletons": True, "small_clusters": {"roles": [F.ROLES["tree_near"]]}})
        np.testing.assert_array_equal(out[2, 2], (216, 173, 92))


class Config(unittest.TestCase):
    def test_targets_from_renders(self):
        tg = F.targets({"native-320": {"size": [320, 180]}, "native-640": {"size": [640, 360]},
                        "ss-1280": {"size": [1280, 720]}})
        self.assertEqual(tg[320], {"native": ("native-320", 1), "ss": ("ss-1280", 4)})
        self.assertEqual(tg[640], {"native": ("native-640", 1), "ss": ("ss-1280", 2)})

    def test_presets_use_known_steps(self):
        known = {"reduce", "legacy", "grade", "snap", "continuous", "cleanup", "accent_colors", "protect_accent",
                 "edge_warp", "sun_halo", "sun_disc", "rim"}
        for scene in (SCENE, SCENE.parent / "alpine-meadow"):   # every scene's presets use only finishing steps
            f = json.loads((scene / "finish.json").read_text())
            for name, p in f.items():
                if not name.startswith("_"):
                    self.assertLessEqual(set(p), known, f"{scene.name}: {name}")
            self.assertIn(f["_export"]["preset"], f)
            self.assertEqual(f["_export"]["res"], 640)

    def test_meadow_recipe_roles(self):
        # Phase 3: the meadow declares its own path role, finished as the bank
        from lib.roles import ROLES, table
        r = json.loads((SCENE.parent / "alpine-meadow/recipe.json").read_text())
        self.assertEqual(r["seeds"]["scene"], 4021)
        self.assertEqual(len(ROLES), 11)
        t = table(r["roles"])
        rs = F.RoleSet(t, json.loads((SCENE.parent / "alpine-meadow/finish.json").read_text())["_roles"])
        self.assertEqual(rs.fold(np.array([t["path"]], np.uint8))[0], ROLES["bank"])

    def test_history_recipes_load(self):
        for path in sorted((SCENE / "history").glob("*.json")) + [SCENE / "recipe.json"]:
            r = json.loads(path.read_text())
            self.assertEqual(r["seeds"]["scene"], 1187, path.name)


class Study1D(unittest.TestCase):
    def test_edge_warp_keeps_interiors_and_other_roles(self):
        H, W = 40, 60
        role = np.zeros((H, W), np.uint8); role[25:] = F.ROLES["water"]
        img = np.zeros((H, W, 3), np.uint8); img[:12] = 200; img[12:25] = 90; img[25:] = 30
        out, n = F.edge_warp(img, role, {"scale_px": 4, "amp": 1, "seed": 3}, 1.0)
        self.assertGreater(n, 0)                                  # the sky band edge moved
        self.assertTrue((out[25:] == img[25:]).all())             # water untouched
        self.assertTrue((out[:9] == 200).all() and (out[16:23] == 90).all())   # interiors unchanged
        out2, _ = F.edge_warp(img, role, {"scale_px": 4, "amp": 1, "seed": 3}, 1.0)
        self.assertTrue((out == out2).all())                      # deterministic

    def test_rim_lights_the_sun_side_edge_only(self):
        H, W = 30, 30
        role = np.zeros((H, W), np.uint8); role[5:28, 10:20] = F.ROLES["tree_near"]
        img = np.zeros((H, W, 3), np.uint8)
        r = {"colors": ["#ffcc00"], "reach": [10.0]}
        out, n = F.rim(img, role, r, [0.95, 0.5])            # sun to the right, at mid height
        lit = (out != img).any(-1)
        self.assertGreater(n, 0)
        self.assertTrue(lit[10:25, 19].all())                     # continuous along the right edge
        self.assertFalse(lit[:, :19].any())                       # nothing on the far side or inside
        self.assertFalse(lit[role != F.ROLES["tree_near"]].any())

    def test_sun_halo_rings_sky_only_and_keeps_the_disc(self):
        H, W = 60, 80
        role = np.zeros((H, W), np.uint8); role[40:] = F.ROLES["mountain"]
        img = np.zeros((H, W, 3), np.uint8); img[...] = (90, 130, 200)
        cy, cx = 30, 40
        yy, xx = np.mgrid[0:H, 0:W]
        disc = np.hypot(xx - cx, yy - cy) <= 2; img[disc] = (255, 250, 235)
        h = {"jitter": 1.0, "scale_px": 3, "rings": [{"r": 0.25, "color": "#b9d2f0"}, {"r": 0.1, "color": "#f3e2ad"}]}
        out, n = F.sun_halo(img, role, h, 1.0, [cx / W, 1 - cy / H])
        changed = (out != img).any(-1)
        self.assertGreater(n, 0)
        self.assertTrue((out[disc] == img[disc]).all())             # the brighter disc stays
        self.assertFalse(changed[role != 0].any())                  # sky only
        self.assertFalse(changed[np.hypot(xx - cx, yy - cy) > 0.25 * H + 2].any())   # within the outer ring
        self.assertEqual(len(np.unique(out[changed], axis=0)), 2)   # authored ring colours only
        out2, _ = F.sun_halo(img, role, h, 1.0, [cx / W, 1 - cy / H])
        self.assertTrue((out == out2).all())



class Roles(unittest.TestCase):
    def test_default_matches_the_constants_before_phase_3(self):
        rs = F.DEFAULT
        self.assertEqual(rs.flat, [1, 2, 3, 4, 5, 7, 8, 9, 10])      # the old FLAT
        self.assertEqual(rs.continuous, [0, 6])                       # the old reduce(continuous=(0, 6))
        g = {k: rs.group(k) for k in ("water", "majority", "near", "rim_target", "rim_occluder")}
        self.assertEqual(g, {"water": [6], "majority": [7], "near": [5], "rim_target": [5], "rim_occluder": [5, 9]})

    def test_scene_declarations_equal_the_default(self):
        for scene in ("mountain-lake", "alpine-meadow"):
            spec = json.loads((SCENE.parent / scene / "finish.json").read_text())["_roles"]
            rs = F.RoleSet(None, spec)   # a build without the meadow's path role: its declaration is unused
            for k in ("flat", "continuous", "groups"):
                self.assertEqual(getattr(rs, k), getattr(F.DEFAULT, k), f"{scene} {k}")

    def test_extra_role_needs_no_finishing_code(self):
        from lib.roles import table
        with self.assertRaises(ValueError):
            table({"bank": 11})
        with self.assertRaises(ValueError):
            table({"path": 7})
        t = table({"path": 11, "moss": 12})
        rs = F.RoleSet(t, {"path": {"as": "bank"}, "bank": {"groups": ["majority"]}, "moss": {"kind": "flat", "groups": ["majority"]}})
        self.assertIn(12, rs.flat)
        self.assertNotIn(11, rs.flat)
        self.assertEqual(rs.group("majority"), [7, 12])
        role = np.array([[11, 12, 7]], np.uint8)
        self.assertEqual(rs.fold(role).tolist(), [[7, 12, 7]])
        self.assertEqual(rs.ids(["moss", 3]), [12, 3])


class SunDisc(unittest.TestCase):
    def test_disc_and_ring_are_round_symmetric_and_on_sky_only(self):
        for d, rd, H in ((7, 11, 90), (10, 14, 90), (7, 11, 180)):
            W = H * 16 // 9
            img = np.zeros((H, W, 3), np.uint8)
            role = np.zeros((H, W), np.uint8)
            role[:, :3] = 2                                           # a mountain at the left edge stays untouched
            s = {"diameter": d, "color": "#fff4d8", "ring": {"diameter": rd, "color": "#f3e2ad"}}
            out, n = F.sun_disc(img, role, s, H / 180, [0.4, 0.6])
            for c in ("#fff4d8", "#f3e2ad"):
                m = (out == hexes(c)[0, 0]).all(-1)
                ys, xs = np.nonzero(m)
                box = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
                self.assertTrue((box == box[::-1]).all() and (box == box[:, ::-1]).all() and (box == box.T).all(), (d, H, c))
            k = H / 180
            self.assertEqual(int((out == hexes("#fff4d8")[0, 0]).all(-1).sum()), n - int((out == hexes("#f3e2ad")[0, 0]).all(-1).sum()))
            self.assertEqual(box.shape[0], round(rd * k))
            self.assertFalse((out[:, :3] != 0).any())
            out2, _ = F.sun_disc(img, role, s, H / 180, [0.4, 0.6])
            self.assertTrue((out == out2).all())



class Animation(unittest.TestCase):
    def test_offsets_are_a_pure_function_of_the_frame_and_zero_at_frame_0(self):
        from lib import animate
        cfg = animate.config("mountain-lake")
        o0 = animate.offsets(cfg, 1187, 0)
        self.assertTrue(all(v == 0.0 for v in o0.values()))
        long = animate.drift_table(cfg, 1187, 30)
        for i in (1, 37, 119):
            self.assertEqual(animate.offsets(cfg, 1187, i), animate.offsets(cfg, 1187, i, long))   # alone = in sequence
        xs = [animate.offsets(cfg, 1187, i)["clouds0.x"] for i in range(0, 300, 3)]
        self.assertTrue(all(b < a for a, b in zip(xs, xs[1:])))         # the drift never reverses
        g = [animate.offsets(cfg, 1187, i)["water.glitter.x"] for i in range(13)]
        self.assertEqual(len(set(g[:6])), 1); self.assertNotEqual(g[5], g[6])   # 5 Hz steps at 30 fps

    def test_snapped_drift_moves_in_whole_output_pixels(self):
        from lib import animate
        cfg = dict(animate.config("mountain-lake"), snap_width=640, snap_inputs=["clouds0.x", "clouds1.x"])
        for i in range(0, 120, 7):
            o = animate.offsets(cfg, 1187, i)
            for k in ("clouds0.x", "clouds1.x"):
                px = o[k] * 360
                self.assertAlmostEqual(px, round(px), places=9)
            if i:
                self.assertNotEqual(o["water.ripple.y"] * 360, round(o["water.ripple.y"] * 360))   # only the listed inputs

    def test_warp_field_follows_its_layer(self):
        from lib import animate
        layer = np.full((720, 1280), 255, np.uint8); layer[100:200, 400:800] = 0; layer[300:340, 0:200] = 1
        cfg = {"snap_inputs": ["clouds0.x", "clouds1.x"]}
        sh = animate.warp_shift(layer, {"clouds0.x": -3 / 360, "clouds1.x": -1 / 360}, cfg, 640, 2)
        self.assertEqual(sh[75, 300], 3); self.assertEqual(sh[160, 50], 1); self.assertEqual(sh[10, 10], 0)
        H, W = 40, 60
        role = np.zeros((H, W), np.uint8); role[10:30, 10:40] = 1
        img = np.zeros((H, W, 3), np.uint8); img[role == 1] = 250
        w = {"roles": ["sky", "cloud"], "scale_px": 5, "amp": 1, "gain": 1.6, "seed": 11}
        a, _ = F.edge_warp(img, role, w, 1.0)
        img2 = np.roll(img, 4, 1); role2 = np.roll(role, 4, 1)
        b, _ = F.edge_warp(img2, role2, w, 1.0, field_dx=np.full((H, W), 4))
        self.assertTrue((np.roll(a, 4, 1)[:, 8:] == b[:, 8:]).all())   # the warped cloud moved rigidly

    def test_flicker_and_motion_match(self):
        from lib import motion
        a = np.zeros((3, 5), np.int64); b = a.copy(); b[1, 2] = 7
        self.assertTrue(motion.matched(np.roll(b, 1, 1), b, [(0, 1)])[1, 3])   # moved right by one: explained
        self.assertFalse(motion.matched(b, a, [(0, 1)])[1, 2])                # appeared in place: not explained
        self.assertEqual(sorted(motion.components(np.array([[1, 1, 0, 1], [0, 0, 0, 1]], bool)).tolist()), [2, 2])


if __name__ == "__main__":
    unittest.main()
