import sys
import unittest
from unittest import mock

try:
    from PySide6.QtWidgets import QApplication
    from water_buddy.ui.control_center import ControlCenterWindow
    PYSIDE_AVAILABLE = True
except ImportError:
    PYSIDE_AVAILABLE = False


class TestControlCenterUI(unittest.TestCase):
    @unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 not installed")
    def test_window_initialization(self):
        # We need a QApplication instance to create widgets
        app = QApplication.instance() or QApplication([])

        mock_app = mock.MagicMock()
        mock_app.cfg = {
            "interval_minutes": 45,
            "snooze_minutes": 10,
            "daily_goal_glasses": 8,
            "sound_enabled": True,
            "start_with_windows": True,
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
            "character_scale": 1.0,
            "character_color": "#5DC2E8",
            "overlay_mode": "slide_in_overlay",
            "character_source": "default",
            "custom_sprites_path": "assets/custom",
            "slide_speed": 15,
        }
        mock_app.paths = mock.MagicMock()
        mock_app.paths.config_path = "dummy_config.json"
        mock_app.paths.stats_path = "dummy_stats.json"
        mock_app.paths.log_path = "dummy_log.log"
        mock_app.stats = mock.MagicMock()
        mock_app.stats.get_today_count.return_value = 3
        mock_app.stats.get_active_streak.return_value = 2
        mock_app.stats.get_best_streak.return_value = 5
        mock_app.stats.get_history.return_value = []
        mock_app.stats.get_today_events.return_value = []
        mock_app.stats.get_weekly_average.return_value = 6.0
        mock_app.stats.get_goal_completion_rate.return_value = 75.0
        mock_app.stats.get_total_glasses.return_value = 42
        mock_app.paused_today = False
        mock_app.tray_available = False
        mock_app.ui_backend = "qt"
        mock_app._in_quiet_hours.return_value = False
        mock_app.startup_status = mock.MagicMock()
        mock_app.startup_status.state = "enabled"
        mock_app.startup_status.message = "dummy startup"
        mock_app.diagnostics = mock.MagicMock()
        mock_app.diagnostics.recent_events.return_value = []
        mock_app.diagnostics.read_log_tail.return_value = []
        mock_app.reminders = mock.MagicMock()
        mock_app.reminders.status_label.return_value = "Next Reminder in: 14m 20s"
        mock_app.reminders.get_pace_status.return_value = ("On track", "track")

        win = ControlCenterWindow(mock_app)

        self.assertEqual(win.spin_interval.value(), 45)
        self.assertEqual(win.spin_snooze.value(), 10)
        self.assertEqual(win.spin_goal.value(), 8)
        self.assertTrue(win.chk_sound.isChecked())
        self.assertTrue(win.chk_startup.isChecked())
        self.assertTrue(win.chk_quiet.isChecked())
        self.assertEqual(win.txt_quiet_start.text(), "23:00")
        self.assertEqual(win.txt_quiet_end.text(), "07:00")

        # Verify toggle switch controls quiet hours fields
        win.chk_quiet.setChecked(False)
        self.assertFalse(win.qh_container.isEnabled())
        win.chk_quiet.setChecked(True)
        self.assertTrue(win.qh_container.isEnabled())

        # Test tab switching and segmented range selector
        win.switch_tab(1)
        self.assertEqual(win.stack.currentIndex(), 1)
        win.switch_tab(2)
        self.assertEqual(win.stack.currentIndex(), 2)
        win.switch_tab(3)
        win._set_history_range(14)
        self.assertEqual(win.range_segmented.current_data(), 14)

        # Verify HTML escaping in diagnostics viewer
        mock_app.diagnostics.read_log_tail.return_value = ["<img src=x onerror=alert(1)>"]
        win.switch_tab(4)
        self.assertIn("<img src=x onerror=alert(1)>", win.diagnostics_browser.toPlainText())

        # Verify theme toggle preserves light/dark custom palette switching
        win._toggle_theme()
        self.assertEqual(win.pal.mode, "light")
        self.assertEqual(win.btn_theme.text(), "Dark mode")

        win.close()


if __name__ == "__main__":
    unittest.main()
