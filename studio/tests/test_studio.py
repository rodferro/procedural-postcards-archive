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
        r = json.loads((SCENE / "recipe.json").read_text())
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
        known = {"reduce", "legacy", "grade", "snap", "continuous", "cleanup", "accent_colors", "protect_accent"}
        f = json.loads((SCENE / "finish.json").read_text())
        for name, p in f.items():
            if not name.startswith("_"):
                self.assertLessEqual(set(p), known, name)
        self.assertIn(f["_export"]["preset"], f)
        self.assertEqual(f["_export"]["res"], 640)

    def test_history_recipes_load(self):
        for path in sorted((SCENE / "history").glob("*.json")) + [SCENE / "recipe.json"]:
            r = json.loads(path.read_text())
            self.assertEqual(r["seeds"]["scene"], 1187, path.name)


if __name__ == "__main__":
    unittest.main()
