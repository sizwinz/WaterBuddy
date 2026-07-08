import json
import tempfile
import unittest
from pathlib import Path

from water_buddy.services.config import ConfigStore, DEFAULTS
from water_buddy.services.paths import AppPaths


class TestConfigStore(unittest.TestCase):
    def make_paths(self, tmp):
        return AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local", repo_root=Path(tmp) / "repo")

    def test_load_migrates_legacy_config_without_deleting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            paths.repo_root.mkdir(parents=True)
            paths.legacy_config_path.write_text(json.dumps({"interval_minutes": 20}), encoding="utf-8")

            store = ConfigStore(paths)
            cfg = store.load()

            self.assertEqual(cfg["interval_minutes"], 20)
            self.assertTrue(paths.legacy_config_path.exists())
            self.assertTrue(paths.config_path.exists())

    def test_load_merges_defaults_and_clamps_bad_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            paths.config_path.parent.mkdir(parents=True)
            paths.config_path.write_text(json.dumps({
                "interval_minutes": -5,
                "snooze_minutes": "bad",
                "daily_goal_glasses": 0,
                "quiet_hours_start": "99:99",
                "overlay_mode": "unknown",
                "custom_sprites_path": "assets/custom"
            }), encoding="utf-8")

            cfg = ConfigStore(paths).load()

            self.assertEqual(cfg["interval_minutes"], DEFAULTS["interval_minutes"])
            self.assertEqual(cfg["snooze_minutes"], DEFAULTS["snooze_minutes"])
            self.assertEqual(cfg["daily_goal_glasses"], DEFAULTS["daily_goal_glasses"])
            self.assertEqual(cfg["quiet_hours_start"], DEFAULTS["quiet_hours_start"])
            self.assertEqual(cfg["overlay_mode"], "slide_in_overlay")

    def test_save_uses_appdata_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            cfg = DEFAULTS.copy()
            cfg["interval_minutes"] = 35

            ConfigStore(paths).save(cfg)

            self.assertEqual(json.loads(paths.config_path.read_text(encoding="utf-8"))["interval_minutes"], 35)
            self.assertFalse(paths.legacy_config_path.exists())


if __name__ == "__main__":
    unittest.main()
