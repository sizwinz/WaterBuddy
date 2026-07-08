"""Water Buddy - application orchestrator and lifecycle management."""
import os
import sys
import threading
import datetime as dt
import tkinter as tk
import queue
import atexit
import signal

from water_buddy.services import config as cfgmod
from water_buddy.services import data as datamod
from water_buddy.services import startup
from water_buddy.services.diagnostics import Diagnostics
from water_buddy.services.paths import AppPaths
from water_buddy.services.reminders import ReminderScheduler
from water_buddy.ui.overlay import CharacterOverlay, ReminderPopup

try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False

try:
    import winsound
    SOUND_AVAILABLE = True
except ImportError:
    SOUND_AVAILABLE = False


class WaterBuddyApp:
    def __init__(self):
        self.paths = AppPaths.default()
        self.paths.ensure_dirs()
        self.diagnostics = Diagnostics(self.paths)
        self.logger = self.diagnostics.configure_logging()
        self.cfg = cfgmod.load_config()
        self.reminders = ReminderScheduler(self.cfg)
        self.root = tk.Tk()
        self.root.withdraw()  # no main window; only the overlay + popups are shown

        # Initialize Qt App for settings / control center
        try:
            from PySide6.QtWidgets import QApplication
            self.qt_app = QApplication.instance() or QApplication([])
            self.qt_available = True
        except ImportError:
            self.qt_app = None
            self.qt_available = False

        self.control_center_win = None

        self.paused_today = False
        self._reminder_job = None
        self.tray_icon = None
        self.tray_thread = None
        self._exiting = False
        self.tray_queue = queue.Queue()
        self._tray_cleaned = False

        atexit.register(self.cleanup_tray)

        def _handle_signal(signum, frame):
            self.cleanup_tray()
            os._exit(0)

        try:
            signal.signal(signal.SIGINT, _handle_signal)
            signal.signal(signal.SIGTERM, _handle_signal)
        except (ValueError, OSError, AttributeError):
            pass

        self.overlay = CharacterOverlay(
            self.root, self.cfg,
            on_drink=self.handle_drink,
            on_snooze=self.handle_snooze,
            on_open_settings=self.open_settings,
            on_quit=self.quit_app,
        )

        root_main = str(self.paths.root_main_path)
        self.startup_status = startup.enable_startup(root_main) if self.cfg.get("start_with_windows") else startup.disable_startup()
        if self.startup_status.state == "error":
            self.diagnostics.warning(self.startup_status.message)

        self._schedule_next_reminder()
        self._start_tray()
        self._poll_tray_queue()
        self._periodic_tray_update()
        if self.qt_available:
            self._periodic_qt_update()

    def _poll_tray_queue(self):
        try:
            while True:
                func = self.tray_queue.get_nowait()
                try:
                    func()
                except Exception as e:
                    if getattr(self, "logger", None):
                        self.logger.exception(f"Error executing tray action: {e}")
        except queue.Empty:
            pass
        if not getattr(self, "_exiting", False):
            self.root.after(50, self._poll_tray_queue)

    def _periodic_tray_update(self):
        self._update_tray_title()
        self.root.after(5000, self._periodic_tray_update)

    def _periodic_qt_update(self):
        if self.qt_available and self.qt_app:
            self.qt_app.processEvents()
        self.root.after(10, self._periodic_qt_update)

    # ---------------- reminder scheduling ----------------
    def _in_quiet_hours(self):
        return self.reminders.in_quiet_hours(dt.datetime.now())

    def _schedule_next_reminder(self, minutes=None):
        if self._reminder_job:
            try:
                self.root.after_cancel(self._reminder_job)
            except tk.TclError:
                pass
        minutes = minutes if minutes is not None else self.cfg["interval_minutes"]
        self._next_reminder_time = self.reminders.next_reminder_time(dt.datetime.now(), minutes)
        self._reminder_job = self.root.after(int(minutes * 60 * 1000), self._fire_reminder)
        self._update_tray_title()

    def test_reminder(self):
        """Manually trigger reminder popup and animation for instant testing/preview."""
        self._fire_reminder(ignore_quiet=True)

    def _fire_reminder(self, ignore_quiet=False):
        if not self.reminders.should_fire(dt.datetime.now(), paused_today=self.paused_today, ignore_quiet=ignore_quiet):
            self._schedule_next_reminder()
            return

        if self.cfg.get("sound_enabled") and SOUND_AVAILABLE:
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except RuntimeError:
                pass

        def show_popup():
            today_count = datamod.get_today_count()
            goal = self.cfg["daily_goal_glasses"]
            message = f"Time to hydrate!\n{today_count}/{goal} glasses today"
            ReminderPopup(self.root, self.cfg, message,
                          on_drink=self.handle_drink, on_snooze=self.handle_snooze)

        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay":
            self.overlay.trigger_slide_in(on_ready_callback=show_popup)
        else:
            self.overlay.set_state("reminder")
            show_popup()

    def handle_drink(self, amount=1):
        datamod.log_drink(amount)
        self._update_tray_title()
        self._schedule_next_reminder()
        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay" and self.overlay.win.state() == "withdrawn":
            self.overlay.trigger_slide_in(on_ready_callback=lambda: self.overlay.set_state("happy"))
        else:
            self.overlay.set_state("happy")

    def handle_snooze(self):
        self._schedule_next_reminder(self.cfg["snooze_minutes"])
        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay" and self.overlay.win.state() == "withdrawn":
            self.overlay.trigger_slide_in(on_ready_callback=lambda: self.overlay.set_state("sleepy"))
        else:
            self.overlay.set_state("sleepy")

    # ---------------- settings ----------------
    def open_settings(self):
        if self.qt_available:
            from water_buddy.ui.control_center import ControlCenterWindow
            if not self.control_center_win:
                self.control_center_win = ControlCenterWindow(self)
            else:
                self.control_center_win.load_data()
            self.control_center_win.show()
            self.control_center_win.raise_()
            self.control_center_win.activateWindow()
        else:
            from water_buddy.ui.settings import SettingsWindow
            SettingsWindow(self.root, self.cfg, on_save=self._apply_settings, on_test=self.test_reminder)

    def _apply_settings(self, new_cfg):
        self.cfg = new_cfg
        self.reminders = ReminderScheduler(self.cfg)
        root_main = str(self.paths.root_main_path)
        self.startup_status = startup.enable_startup(root_main) if self.cfg.get("start_with_windows") else startup.disable_startup()
        if self.startup_status.state == "error":
            self.diagnostics.warning(self.startup_status.message)
        # Rebuild the overlay so color/size/mode changes take effect immediately.
        self.overlay.destroy()
        self.overlay = CharacterOverlay(
            self.root, self.cfg,
            on_drink=self.handle_drink,
            on_snooze=self.handle_snooze,
            on_open_settings=self.open_settings,
            on_quit=self.quit_app,
        )
        self._schedule_next_reminder()
        self._update_tray_title()

    # ---------------- system tray ----------------
    def _make_tray_image(self):
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([4, 4, 60, 60], fill=(93, 194, 232, 255))
        d.ellipse([18, 20, 30, 32], fill=(30, 30, 40, 255))
        d.ellipse([34, 20, 46, 32], fill=(30, 30, 40, 255))
        return img

    def _get_timer_status_label(self, item=None):
        return self.reminders.status_label(
            dt.datetime.now(),
            getattr(self, "_next_reminder_time", None),
            paused_today=self.paused_today,
        )

    def _start_tray(self):
        if not TRAY_AVAILABLE:
            return
        menu = pystray.Menu(
            pystray.MenuItem(self._get_timer_status_label, lambda: None, enabled=False),
            pystray.MenuItem("Test Reminder & Animation", lambda: self.tray_queue.put(self.test_reminder)),
            pystray.MenuItem("I drank 1 Glass", lambda: self.tray_queue.put(lambda: self.handle_drink(1))),
            pystray.MenuItem("I drank 1 Bottle", lambda: self.tray_queue.put(lambda: self.handle_drink(2))),
            pystray.MenuItem(lambda item: f"Snooze {self.cfg['snooze_minutes']} min",
                              lambda: self.tray_queue.put(self.handle_snooze)),
            pystray.MenuItem("Pause today", lambda: self.tray_queue.put(self._toggle_pause), checked=lambda item: self.paused_today),
            pystray.MenuItem("Control Center", lambda: self.tray_queue.put(self.open_settings)),
            pystray.MenuItem("Quit", lambda: self.tray_queue.put(self.quit_app)),
        )
        self.tray_icon = pystray.Icon("water_buddy", self._make_tray_image(), "Water Buddy", menu, action=lambda icon, item: self.tray_queue.put(self.open_settings))
        self.tray_thread = threading.Thread(target=self.tray_icon.run, name="WaterBuddyTray", daemon=True)
        self.tray_thread.start()

    def _toggle_pause(self, icon=None, item=None):
        self.paused_today = not self.paused_today

    def _update_tray_title(self):
        if self.tray_icon:
            count = datamod.get_today_count()
            goal = self.cfg["daily_goal_glasses"]
            status = self._get_timer_status_label()
            self.tray_icon.title = f"Water Buddy ({count}/{goal})\n{status}"

    # ---------------- lifecycle ----------------
    def cleanup_tray(self):
        if getattr(self, "_tray_cleaned", False):
            return
        self._tray_cleaned = True

        if getattr(self, "_reminder_job", None):
            try:
                self.root.after_cancel(self._reminder_job)
            except Exception:
                pass

        if getattr(self, "tray_icon", None):
            try:
                self.tray_icon.stop()
            except Exception:
                pass

        if getattr(self, "tray_thread", None) and self.tray_thread.is_alive():
            if self.tray_thread.ident != threading.current_thread().ident:
                try:
                    self.tray_thread.join(timeout=2.0)
                except Exception:
                    pass

    def quit_app(self):
        if getattr(self, "_exiting", False):
            return
        self._exiting = True

        self.cleanup_tray()

        if getattr(self, "control_center_win", None):
            try:
                self.control_center_win.close()
            except Exception:
                pass

        if getattr(self, "qt_app", None):
            try:
                self.qt_app.quit()
            except Exception:
                pass

        try:
            self.root.quit()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

        os._exit(0)

    def run(self):
        try:
            self.root.mainloop()
        except (KeyboardInterrupt, SystemExit):
            pass
        except Exception as e:
            if getattr(self, "logger", None):
                self.logger.exception(f"Unhandled exception in mainloop: {e}")
        finally:
            self.quit_app()


if __name__ == "__main__":
    app = WaterBuddyApp()
    app.run()
