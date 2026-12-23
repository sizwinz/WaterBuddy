import csv
import datetime as dt
import json
import tempfile
import unittest
import wave
from pathlib import Path

from water_buddy.services.config import ConfigStore, DEFAULTS
from water_buddy.services.data import StatsStore
from water_buddy.services.diagnostics import Diagnostics
from water_buddy.services.paths import AppPaths
from water_buddy.services.reminders import ReminderScheduler
from water_buddy.services.single_instance import SingleInstanceLock
from water_buddy.services.sound import ensure_sound_file


class TestServicesV2(unittest.TestCase):
    def _make_paths(self, tmp: str) -> AppPaths:
        return AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local", repo_root=Path(tmp) / "repo")

    def test_config_validates_new_fields_and_hex_color(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(self._make_paths(tmp))
            cfg = store.validate({
                "character_color": "invalid!!",
                "character_accessory": "jetpack",
                "sound_style": "airhorn",
                "theme_mode": "neon",
                "glass_ml": 5,
                "character_name": "   ",
                "pause_until_date": "not-a-date",
                "unknown_custom_key": "keep-me",
            })
            self.assertEqual(cfg["character_color"], DEFAULTS["character_color"])
            self.assertEqual(cfg["character_accessory"], "leaf")
            self.assertEqual(cfg["sound_style"], "droplet")
            self.assertEqual(cfg["theme_mode"], "dark")
            self.assertEqual(cfg["glass_ml"], DEFAULTS["glass_ml"])
            self.assertEqual(cfg["character_name"], "Dripsy")
            self.assertIsNone(cfg["pause_until_date"])
            self.assertEqual(cfg["unknown_custom_key"], "keep-me")

    def test_stats_undo_events_streaks_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self._make_paths(tmp)
            store = StatsStore(paths)
            now = dt.datetime(2026, 12, 23, 14, 15)

            # Seed past 3 days meeting goal
            paths.stats_path.parent.mkdir(parents=True, exist_ok=True)
            paths.stats_path.write_text(json.dumps({
                "2026-12-19": 8,
                "2026-12-20": 9,
                "2026-12-21": 8,
                "2026-12-22": 8,
                "2026-12-23": 2,
            }), encoding="utf-8")

            # Strict streak is 0 today, active streak preserves yesterday's 4-day run!
            self.assertEqual(store.get_streak(8, today=now.date()), 0)
            self.assertEqual(store.get_active_streak(8, today=now.date()), 4)
            self.assertEqual(store.get_best_streak(8), 4)

            store.log_drink(2, label="Bottle", now=now)
            self.assertEqual(store.get_today_count(now.date()), 4)
            events = store.get_today_events(now.date())
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["label"], "Bottle")

            after_undo = store.undo_last_drink(now.date())
            self.assertEqual(after_undo, 2)
            self.assertEqual(store.get_today_events(now.date()), [])

            csv_path = paths.exports_dir / "out.csv"
            store.export_csv(csv_path, glass_ml=250)
            rows = list(csv.reader(csv_path.read_text(encoding="utf-8").splitlines()))
            self.assertEqual(rows[0], ["date", "glasses", "estimated_ml"])
            self.assertGreaterEqual(len(rows), 6)

            store.reset_today(now.date())
            self.assertEqual(store.get_today_count(now.date()), 0)

    def test_reminder_pause_expiry_is_due_and_pace(self):
        sched = ReminderScheduler({
            "interval_minutes": 45,
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
            "character_name": "Dripsy",
        })
        today = dt.datetime(2026, 12, 23, 15, 0)
        self.assertTrue(sched.is_paused(today, pause_until_date="2026-12-23"))
        self.assertFalse(sched.is_paused(today, pause_until_date="2026-12-22"))

        self.assertTrue(sched.is_due(today, today - dt.timedelta(seconds=5)))
        self.assertFalse(sched.is_due(today, today + dt.timedelta(seconds=5)))
        self.assertFalse(sched.is_due(today, today - dt.timedelta(seconds=5), pause_until_date="2026-12-23"))

        q_night = dt.datetime(2026, 12, 23, 23, 30)
        lbl = sched.status_label(q_night, None, paused_today=False)
        self.assertIn("7:00 AM", lbl)

        pace_done, kind_done = sched.get_pace_status(today, 8, 8)
        self.assertEqual(kind_done, "done")
        self.assertIn("reached", pace_done.lower())

        msg = sched.get_reminder_message(3, 8, streak=2, seed=42)
        self.assertIsInstance(msg, str)
        self.assertGreater(len(msg), 5)

    def test_sound_synthesizer_generates_valid_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            for style in ("droplet", "chime", "gentle"):
                wav_path = ensure_sound_file(Path(tmp), style)
                self.assertIsNotNone(wav_path)
                self.assertTrue(wav_path.exists())
                with wave.open(str(wav_path), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertGreater(wf.getnframes(), 1000)
            self.assertIsNone(ensure_sound_file(Path(tmp), "system"))

    def test_single_instance_lock_recovers_stale_pid(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_file = Path(tmp) / "wb.lock"
            lock_file.write_text("99999999", encoding="utf-8")
            lock = SingleInstanceLock(lock_file)
            self.assertTrue(lock.acquire())
            lock.release()
            self.assertFalse(lock_file.exists())

    def test_diagnostics_summary_tail_and_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            diag = Diagnostics(self._make_paths(tmp))
            diag.warning("test warning")
            summary = diag.system_summary(active_backend="qt")
            self.assertEqual(summary["active_backend"], "qt")
            self.assertEqual(len(diag.recent_events()), 1)
            self.assertTrue(any("test warning" in line for line in diag.read_log_tail(10)))
            diag.clear_events()
            self.assertEqual(diag.recent_events(), [])
            diag.close()


if __name__ == "__main__":
    unittest.main()
