"""Water Buddy - application orchestrator and lifecycle management."""
import os
import sys
import threading
import datetime as dt
import tkinter as tk

from water_buddy.services import config as cfgmod
from water_buddy.services import data as datamod
from water_buddy.services import startup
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
        self.cfg = cfgmod.load_config()
        self.root = tk.Tk()
        self.root.withdraw()  # no main window; only the overlay + popups are shown

        self.paused_today = False
        self._reminder_job = None
        self.tray_icon = None

        self.overlay = CharacterOverlay(
            self.root, self.cfg,
            on_drink=self.handle_drink,
            on_snooze=self.handle_snooze,
            on_open_settings=self.open_settings,
            on_quit=self.quit_app,
        )

        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        root_main = os.path.join(project_root, "main.py")

        if self.cfg.get("start_with_windows"):
            startup.enable_startup(root_main)
        else:
            startup.disable_startup()

        self._schedule_next_reminder()
        self._start_tray()
        self._periodic_tray_update()

    def _periodic_tray_update(self):
        self._update_tray_title()
        self.root.after(5000, self._periodic_tray_update)

    # ---------------- reminder scheduling ----------------
    def _in_quiet_hours(self):
        if not self.cfg.get("quiet_hours_enabled"):
            return False
        now = dt.datetime.now().time()
        try:
            start = dt.datetime.strptime(self.cfg["quiet_hours_start"], "%H:%M").time()
            end = dt.datetime.strptime(self.cfg["quiet_hours_end"], "%H:%M").time()
        except ValueError:
            return False
        if start <= end:
            return start <= now <= end
        return now >= start or now <= end  # overnight range, e.g. 23:00 -> 07:00

    def _schedule_next_reminder(self, minutes=None):
        if self._reminder_job:
            try:
                self.root.after_cancel(self._reminder_job)
            except tk.TclError:
                pass
        minutes = minutes if minutes is not None else self.cfg["interval_minutes"]
        self._next_reminder_time = dt.datetime.now() + dt.timedelta(minutes=minutes)
        self._reminder_job = self.root.after(int(minutes * 60 * 1000), self._fire_reminder)
        self._update_tray_title()

    def test_reminder(self):
        """Manually trigger reminder popup and animation for instant testing/preview."""
        self._fire_reminder(ignore_quiet=True)

    def _fire_reminder(self, ignore_quiet=False):
        if not ignore_quiet and (self.paused_today or self._in_quiet_hours()):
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
            message = f"Time to hydrate! \U0001F4A7\n{today_count}/{goal} glasses today"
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
        from water_buddy.ui.settings import SettingsWindow
        SettingsWindow(self.root, self.cfg, on_save=self._apply_settings, on_test=self.test_reminder)

    def _apply_settings(self, new_cfg):
        self.cfg = new_cfg
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        root_main = os.path.join(project_root, "main.py")
        if self.cfg.get("start_with_windows"):
            startup.enable_startup(root_main)
        else:
            startup.disable_startup()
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
        if self.paused_today:
            return "⏱ Status: Paused Today"
        if self._in_quiet_hours():
            return "⏱ Status: Quiet Hours (No reminders)"
        if not hasattr(self, "_next_reminder_time") or not self._next_reminder_time:
            return "⏱ Next Reminder: Not scheduled"
        now = dt.datetime.now()
        if now >= self._next_reminder_time:
            return "⏱ Next Reminder: Due now / Triggering..."
        diff = int((self._next_reminder_time - now).total_seconds())
        mins, secs = divmod(diff, 60)
        time_str = self._next_reminder_time.strftime("%I:%M %p").lstrip("0")
        return f"⏱ Next Reminder in: {mins}m {secs}s (at {time_str})"

    def _start_tray(self):
        if not TRAY_AVAILABLE:
            return
        menu = pystray.Menu(
            pystray.MenuItem(self._get_timer_status_label, lambda: None, enabled=False),
            pystray.MenuItem("Test Reminder & Animation 🚀", lambda: self.root.after(0, self.test_reminder)),
            pystray.MenuItem("I drank 1 Glass 💧", lambda: self.root.after(0, lambda: self.handle_drink(1))),
            pystray.MenuItem("I drank 1 Bottle 🍼", lambda: self.root.after(0, lambda: self.handle_drink(2))),
            pystray.MenuItem(lambda item: f"Snooze {self.cfg['snooze_minutes']} min",
                              lambda: self.root.after(0, self.handle_snooze)),
            pystray.MenuItem("Pause today", self._toggle_pause, checked=lambda item: self.paused_today),
            pystray.MenuItem("Settings", lambda: self.root.after(0, self.open_settings)),
            pystray.MenuItem("Quit", lambda: self.root.after(0, self.quit_app)),
        )
        self.tray_icon = pystray.Icon("water_buddy", self._make_tray_image(), "Water Buddy", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _toggle_pause(self, icon=None, item=None):
        self.paused_today = not self.paused_today

    def _update_tray_title(self):
        if self.tray_icon:
            count = datamod.get_today_count()
            goal = self.cfg["daily_goal_glasses"]
            status = self._get_timer_status_label()
            self.tray_icon.title = f"Water Buddy ({count}/{goal})\n{status}"

    # ---------------- lifecycle ----------------
    def quit_app(self):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.quit()
        self.root.destroy()
        sys.exit(0)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = WaterBuddyApp()
    app.run()
