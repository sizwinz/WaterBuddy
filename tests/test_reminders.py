import datetime as dt
import unittest

from water_buddy.services.reminders import ReminderScheduler


class TestReminderScheduler(unittest.TestCase):
    def test_quiet_hours_same_day(self):
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "09:00",
            "quiet_hours_end": "17:00",
        })

        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 12, 0)))
        self.assertFalse(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 18, 0)))

    def test_quiet_hours_overnight(self):
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
        })

        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 23, 30)))
        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 8, 6, 30)))
        self.assertFalse(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 12, 0)))

    def test_next_reminder_uses_interval_or_override(self):
        now = dt.datetime(2026, 7, 7, 10, 0)
        scheduler = ReminderScheduler({"interval_minutes": 45, "snooze_minutes": 10})

        self.assertEqual(scheduler.next_reminder_time(now), dt.datetime(2026, 7, 7, 10, 45))
        self.assertEqual(scheduler.next_reminder_time(now, minutes=10), dt.datetime(2026, 7, 7, 10, 10))

    def test_should_fire_respects_pause_and_quiet_hours(self):
        now = dt.datetime(2026, 7, 7, 23, 30)
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
        })

        self.assertFalse(scheduler.should_fire(now, paused_today=False))
        self.assertFalse(scheduler.should_fire(now, paused_today=True, ignore_quiet=True))
        self.assertTrue(scheduler.should_fire(now, paused_today=False, ignore_quiet=True))

    def test_status_label(self):
        now = dt.datetime(2026, 7, 7, 10, 0, 0)
        next_time = dt.datetime(2026, 7, 7, 10, 14, 20)
        scheduler = ReminderScheduler({"quiet_hours_enabled": False})

        self.assertEqual(
            scheduler.status_label(now, next_time, paused_today=False),
            "Next Reminder in: 14m 20s (at 10:14 AM)",
        )


if __name__ == "__main__":
    unittest.main()
