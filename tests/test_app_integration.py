import datetime as dt
import unittest

from water_buddy.services.reminders import ReminderScheduler


class TestAppIntegrationDecisions(unittest.TestCase):
    def test_status_label_keeps_legacy_tray_prefix_compatible(self):
        scheduler = ReminderScheduler({"quiet_hours_enabled": False})
        now = dt.datetime(2026, 7, 7, 10, 0)
        next_time = dt.datetime(2026, 7, 7, 10, 1)

        label = scheduler.status_label(now, next_time, paused_today=False)

        self.assertEqual(label, "Next Reminder in: 1m 0s (at 10:01 AM)")


if __name__ == "__main__":
    unittest.main()
