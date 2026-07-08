import json
import tempfile
import unittest
from pathlib import Path

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


class TestAppPathsAndStorage(unittest.TestCase):
    def test_app_paths_uses_injected_base_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local")

            self.assertEqual(paths.config_path, Path(tmp) / "roaming" / "WaterBuddy" / "config.json")
            self.assertEqual(paths.stats_path, Path(tmp) / "roaming" / "WaterBuddy" / "stats.json")
            self.assertEqual(paths.log_path, Path(tmp) / "local" / "WaterBuddy" / "logs" / "waterbuddy.log")
            self.assertEqual(paths.cache_dir, Path(tmp) / "local" / "WaterBuddy" / "cache")

    def test_json_store_recovers_from_backup_when_primary_is_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            backup = Path(tmp) / "config.json.bak"
            path.write_text("{bad json", encoding="utf-8")
            backup.write_text(json.dumps({"interval_minutes": 30}), encoding="utf-8")

            store = JsonStore(path)
            result = store.load(default={"interval_minutes": 45})

            self.assertEqual(result.data["interval_minutes"], 30)
            self.assertEqual(result.source, "backup")
            self.assertTrue(result.recovered)

    def test_json_store_safe_save_writes_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stats.json"
            path.write_text(json.dumps({"2026-07-06": 8}), encoding="utf-8")

            store = JsonStore(path)
            store.save({"2026-07-07": 2})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"2026-07-07": 2})
            self.assertEqual(json.loads(Path(f"{path}.bak").read_text(encoding="utf-8")), {"2026-07-06": 8})

    def test_json_store_safe_save_preserves_valid_backup_when_primary_is_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            backup = Path(tmp) / "config.json.bak"
            path.write_text("{bad json", encoding="utf-8")
            backup.write_text(json.dumps({"interval_minutes": 30}), encoding="utf-8")

            store = JsonStore(path)
            store.save({"interval_minutes": 15})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"interval_minutes": 15})
            self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), {"interval_minutes": 30})

    def test_json_store_recovers_from_backup_when_primary_is_non_dict_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            backup = Path(tmp) / "config.json.bak"
            path.write_text("[]", encoding="utf-8")
            backup.write_text(json.dumps({"interval_minutes": 30}), encoding="utf-8")

            store = JsonStore(path)
            result = store.load(default={"interval_minutes": 45})

            self.assertEqual(result.data["interval_minutes"], 30)
            self.assertEqual(result.source, "backup")
            self.assertTrue(result.recovered)

    def test_copy_if_missing_leaves_source_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "root_stats.json"
            target = Path(tmp) / "appdata" / "stats.json"
            source.write_text(json.dumps({"2026-07-07": 5}), encoding="utf-8")

            copied = copy_if_missing(source, target)

            self.assertTrue(copied)
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), {"2026-07-07": 5})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"2026-07-07": 5})


if __name__ == "__main__":
    unittest.main()
