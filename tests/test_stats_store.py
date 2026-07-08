import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from water_buddy.services.data import StatsStore
from water_buddy.services.paths import AppPaths


class TestStatsStore(unittest.TestCase):
    def make_store(self, tmp):
        paths = AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local", repo_root=Path(tmp) / "repo")
        return StatsStore(paths), paths

    def test_log_drink_uses_appdata_stats_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)

            count = store.log_drink(2)

            self.assertEqual(count, 2)
            self.assertEqual(json.loads(paths.stats_path.read_text(encoding="utf-8"))[date.today().isoformat()], 2)
            self.assertFalse(paths.legacy_stats_path.exists())

    def test_load_migrates_legacy_stats_without_deleting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.repo_root.mkdir(parents=True)
            paths.legacy_stats_path.write_text(json.dumps({date.today().isoformat(): 4}), encoding="utf-8")

            self.assertEqual(store.get_today_count(), 4)
            self.assertTrue(paths.legacy_stats_path.exists())
            self.assertTrue(paths.stats_path.exists())

    def test_get_history_returns_oldest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.stats_path.parent.mkdir(parents=True)
            today = date.today()
            paths.stats_path.write_text(json.dumps({
                today.isoformat(): 3,
                (today - timedelta(days=1)).isoformat(): 2
            }), encoding="utf-8")

            history = store.get_history(days=2)

            self.assertEqual(history, [
                ((today - timedelta(days=1)).isoformat(), 2),
                (today.isoformat(), 3),
            ])

    def test_get_streak_counts_consecutive_goal_days(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.stats_path.parent.mkdir(parents=True)
            today = date.today()
            paths.stats_path.write_text(json.dumps({
                today.isoformat(): 8,
                (today - timedelta(days=1)).isoformat(): 8,
                (today - timedelta(days=2)).isoformat(): 4
            }), encoding="utf-8")

            self.assertEqual(store.get_streak(8), 2)


if __name__ == "__main__":
    unittest.main()
