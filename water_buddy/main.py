"""Water Buddy v2.0 — Unified application orchestrator.

Prefers a single pure PySide6 event loop for:
  - True 32-bit RGBA translucent desktop companion overlay (zero magenta fringe!)
  - Native QSystemTrayIcon with Dripsy 2.0 live hydration-ring icon
  - Modern 5-tab Control Center with Dark/Light themes

Falls back gracefully to Tkinter when PySide6 is unavailable (or with --ui tk).
"""
from __future__ import annotations

import atexit
import datetime as dt
import os
import queue
import signal
import sys
import threading
from pathlib import Path
from typing import Any

from water_buddy import __version__
from water_buddy.graphics import character
from water_buddy.services import config as cfgmod
from water_buddy.services import data as datamod
from water_buddy.services import sound as soundmod
from water_buddy.services import startup
from water_buddy.services.diagnostics import Diagnostics
from water_buddy.services.paths import AppPaths
from water_buddy.services.reminders import ReminderScheduler
from water_buddy.services.single_instance import SingleInstanceLock


def _try_import_qt() -> bool:
    try:
        from PySide6.QtWidgets import QApplication  # noqa: F401
        return True
    except Exception:
        return False


def _try_import_pystray() -> tuple[Any, bool]:
    try:
        import pystray
        return pystray, True
    except Exception:
        # Note: pystray can raise Xlib DisplayNameError (not just ImportError) on headless Linux
        return None, False


class _TkCompatDispatcher:
    """Small shim exposing `.after(0, fn)` so ControlCenter works uniformly in pure-Qt mode."""

    def __init__(self, qtimer_cls: Any):
        self._qtimer_cls = qtimer_cls

    def after(self, ms: int, fn: Any) -> None:
        self._qtimer_cls.singleShot(max(0, int(ms)), fn)


class WaterBuddyApp:
    def __init__(self, ui_backend: str | None = None, reset_position: bool = False):
        self.paths = AppPaths.default()
        self.paths.ensure_dirs()
        self.diagnostics = Diagnostics(self.paths)
        self.logger = self.diagnostics.configure_logging()

        self.config_store = cfgmod.ConfigStore(self.paths)
        self.stats = datamod.StatsStore(self.paths)
        cfgmod.set_default_store(self.config_store)
        datamod.set_default_store(self.stats)

        self.cfg: dict[str, Any] = self.config_store.load()
        if self.config_store.migrated_from_legacy:
            self.diagnostics.info(f"Migrated legacy config to {self.paths.config_path}")
        if self.config_store.last_recovery_message:
            self.diagnostics.warning(self.config_store.last_recovery_message)
        if reset_position:
            self.cfg["character_x"] = None
            self.cfg["character_y"] = None
            self.config_store.save(self.cfg)

        self.reminders = ReminderScheduler(self.cfg)
        self.instance_lock = SingleInstanceLock(self.paths.lock_path)
        self._lock_acquired = self.instance_lock.acquire()
        if not self._lock_acquired:
            self.diagnostics.warning("Another Water Buddy instance appears to be running.")

        self.paused_today = self._is_pause_active(dt.datetime.now())
        self._next_reminder_time: dt.datetime | None = None
        self._last_tray_sig: tuple[Any, ...] | None = None
        self._exiting = False
        self._shutdown_requested = False
        self._tray_cleaned = False
        self.tray_available = False

        # Runtime handles
        self.qt_app: Any = None
        self.root: Any = None
        self.overlay: Any = None
        self.active_popup: Any = None
        self.control_center_win: Any = None
        self.tray_icon: Any = None
        self.tray_thread: threading.Thread | None = None
        self.tray_queue: queue.Queue[Any] = queue.Queue()
        self._heartbeat_timer: Any = None
        self._tk_heartbeat_job: Any = None

        requested = (ui_backend or self.cfg.get("ui_backend") or "auto").lower()
        qt_ok = _try_import_qt()
        if requested == "tk":
            self.ui_backend = "tk"
        elif requested == "qt" and qt_ok:
            self.ui_backend = "qt"
        else:
            self.ui_backend = "qt" if qt_ok else "tk"

        atexit.register(self._cleanup_resources)
        self._install_signal_handlers()

        # Startup registration check/sync
        root_main = str(self.paths.root_main_path)
        self.startup_status = (
            startup.enable_startup(root_main)
            if self.cfg.get("start_with_windows")
            else startup.disable_startup()
        )
        if self.startup_status.state == "error":
            self.diagnostics.warning(self.startup_status.message)

        if self.ui_backend == "qt":
            self._init_qt_backend()
        else:
            self._init_tk_backend()

        self._schedule_next_reminder()
        self._update_tray_title()
        self.diagnostics.info(f"Water Buddy v{__version__} started (backend={self.ui_backend})")

    # ------------------------------------------------------------------
    # Signal handling & pause helpers
    # ------------------------------------------------------------------
    def _install_signal_handlers(self) -> None:
        def _handle(_signum: int, _frame: Any) -> None:
            self._shutdown_requested = True

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, _handle)
            except (ValueError, OSError, AttributeError):
                pass

    def _is_pause_active(self, now: dt.datetime) -> bool:
        return self.reminders.is_paused(now, paused_today=False, pause_until_date=self.cfg.get("pause_until_date"))

    def _hydration_ratio(self) -> float:
        goal = max(1, int(self.cfg.get("daily_goal_glasses", 8)))
        return min(1.0, self.stats.get_today_count() / float(goal))

    def _in_quiet_hours(self) -> bool:
        return self.reminders.in_quiet_hours(dt.datetime.now())

    def _get_timer_status_label(self, _item: Any = None) -> str:
        return self.reminders.status_label(
            dt.datetime.now(),
            self._next_reminder_time,
            paused_today=self.paused_today,
            pause_until_date=self.cfg.get("pause_until_date"),
        )

    # ------------------------------------------------------------------
    # Qt backend initialization (preferred single-loop architecture)
    # ------------------------------------------------------------------
    def _init_qt_backend(self) -> None:
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

        from water_buddy.ui.qt_overlay import QtCharacterOverlay
        from water_buddy.ui.widgets import pil_to_qpixmap
        from water_buddy.ui.win32_window import set_app_user_model_id

        set_app_user_model_id()

        self.qt_app = QApplication.instance() or QApplication(sys.argv)
        self.qt_app.setQuitOnLastWindowClosed(False)
        self.qt_app.setApplicationName("Water Buddy")
        self.qt_app.setApplicationVersion(__version__)
        self.root = _TkCompatDispatcher(QTimer)

        tray_img = character.render_tray_icon(
            color=self.cfg.get("character_color", "#4CC3F7"),
            size=64,
            progress=self._hydration_ratio(),
            paused=self.paused_today,
            quiet=self._in_quiet_hours(),
            accessory=self.cfg.get("character_accessory", "leaf"),
        )
        self._has_brand_icon = False
        for candidate in (self.paths.icon_path, self.paths.logo_path):
            if candidate.exists():
                self.qt_app.setWindowIcon(QIcon(str(candidate)))
                self._has_brand_icon = True
                break
        if not self._has_brand_icon:
            self.qt_app.setWindowIcon(QIcon(pil_to_qpixmap(tray_img)))

        self.overlay = QtCharacterOverlay(
            cfg=self.cfg,
            on_drink=self.handle_drink,
            on_snooze=self.handle_snooze,
            on_undo=self.handle_undo_drink,
            on_toggle_pause=self._toggle_pause,
            on_open_settings=self.open_settings,
            on_quit=self.quit_app,
            on_position_changed=self._save_position,
            get_status=self._get_timer_status_label,
            get_hydration_ratio=self._hydration_ratio,
            is_paused=lambda: self.paused_today,
        )

        # Native Qt system tray icon
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_available = True
            tray = QSystemTrayIcon(QIcon(pil_to_qpixmap(tray_img)), self.qt_app)
            menu = QMenu()
            self._qt_tray_status_act = menu.addAction(self._get_timer_status_label())
            self._qt_tray_status_act.setEnabled(False)
            menu.addSeparator()
            menu.addAction("Test Reminder", self.test_reminder)
            glass_ml = int(self.cfg.get("glass_ml", 250))
            bottle_ml = int(self.cfg.get("bottle_ml", 500))
            b_glasses = max(1, int(round(bottle_ml / max(1, glass_ml))))
            menu.addAction(f"Log 1 Glass ({glass_ml} ml)", lambda: self.handle_drink(1))
            menu.addAction(f"Log 1 Bottle ({bottle_ml} ml)", lambda: self.handle_drink(b_glasses))
            menu.addAction("Undo Last Drink", self.handle_undo_drink)
            self._qt_tray_snooze_act = menu.addAction(
                f"Snooze {self.cfg.get('snooze_minutes', 10)} min", self.handle_snooze
            )
            self._qt_tray_pause_act = menu.addAction("Pause Today", self._toggle_pause)
            menu.addSeparator()
            menu.addAction("Open Control Center", self.open_settings)
            menu.addAction("Quit Water Buddy", self.quit_app)
            tray.setContextMenu(menu)
            tray.activated.connect(self._on_qt_tray_activated)
            tray.show()
            self.tray_icon = tray

        # 1-second wall-clock heartbeat (survives sleep/hibernate & auto-resets pause at midnight)
        self._heartbeat_timer = QTimer()
        self._heartbeat_timer.timeout.connect(self._heartbeat)
        self._heartbeat_timer.start(1000)

    def _on_qt_tray_activated(self, reason: Any) -> None:
        from PySide6.QtWidgets import QSystemTrayIcon
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_settings()

    # ------------------------------------------------------------------
    # Tkinter fallback backend
    # ------------------------------------------------------------------
    def _init_tk_backend(self) -> None:
        import tkinter as tk
        from water_buddy.ui.overlay import CharacterOverlay

        self.root = tk.Tk()
        self.root.withdraw()
        self.overlay = CharacterOverlay(
            self.root,
            self.cfg,
            on_drink=self.handle_drink,
            on_snooze=self.handle_snooze,
            on_open_settings=self.open_settings,
            on_quit=self.quit_app,
            on_position_changed=self._save_position,
            on_undo=self.handle_undo_drink,
            on_toggle_pause=self._toggle_pause,
        )
        self._start_pystray()
        self._poll_tray_queue()
        self._tk_heartbeat_tick()

    def _start_pystray(self) -> None:
        pystray, ok = _try_import_pystray()
        if not ok or pystray is None:
            self.diagnostics.info("System tray (pystray) unavailable in this environment.")
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem(self._get_timer_status_label, lambda: None, enabled=False),
                pystray.MenuItem("Test Reminder", lambda: self.tray_queue.put(self.test_reminder)),
                pystray.MenuItem("Log 1 Glass", lambda: self.tray_queue.put(lambda: self.handle_drink(1))),
                pystray.MenuItem("Log 1 Bottle", lambda: self.tray_queue.put(lambda: self.handle_drink(2))),
                pystray.MenuItem("Undo Last Drink", lambda: self.tray_queue.put(self.handle_undo_drink)),
                pystray.MenuItem(
                    lambda _item: f"Snooze {self.cfg.get('snooze_minutes', 10)} min",
                    lambda: self.tray_queue.put(self.handle_snooze),
                ),
                pystray.MenuItem(
                    "Pause today",
                    lambda: self.tray_queue.put(self._toggle_pause),
                    checked=lambda _item: self.paused_today,
                ),
                pystray.MenuItem("Settings", lambda: self.tray_queue.put(self.open_settings), default=True),
                pystray.MenuItem("Quit", lambda: self.tray_queue.put(self.quit_app)),
            )
            icon_img = character.render_tray_icon(
                color=self.cfg.get("character_color", "#4CC3F7"),
                size=64,
                progress=self._hydration_ratio(),
                paused=self.paused_today,
                quiet=self._in_quiet_hours(),
                accessory=self.cfg.get("character_accessory", "leaf"),
            )
            self.tray_icon = pystray.Icon(
                "water_buddy",
                icon_img,
                "Water Buddy",
                menu,
            )
            self.tray_thread = threading.Thread(target=self.tray_icon.run, name="WaterBuddyTray", daemon=True)
            self.tray_thread.start()
            self.tray_available = True
        except Exception as exc:
            self.diagnostics.warning(f"Could not start pystray icon: {exc}")

    def _poll_tray_queue(self) -> None:
        try:
            while True:
                func = self.tray_queue.get_nowait()
                try:
                    func()
                except Exception as exc:
                    self.logger.exception("Error executing tray action: %s", exc)
        except queue.Empty:
            pass
        if not self._exiting and self.root is not None:
            self.root.after(80, self._poll_tray_queue)

    def _tk_heartbeat_tick(self) -> None:
        if self._exiting:
            return
        self._heartbeat()
        self._tk_heartbeat_job = self.root.after(1000, self._tk_heartbeat_tick)

    # ------------------------------------------------------------------
    # Heartbeat & Reminder scheduling (wall-clock safe!)
    # ------------------------------------------------------------------
    def _heartbeat(self) -> None:
        if self._shutdown_requested and not self._exiting:
            self.quit_app()
            return
        now = dt.datetime.now()
        # Automatically clear pause when midnight passes
        pause_date = self.cfg.get("pause_until_date")
        if self.paused_today and pause_date and str(pause_date) < now.date().isoformat():
            self.paused_today = False
            self.cfg["pause_until_date"] = None
            self.config_store.save(self.cfg)
            self.diagnostics.info("New day started — reminders resumed automatically.")

        if self._next_reminder_time is not None and now >= self._next_reminder_time:
            if self.reminders.is_due(now, self._next_reminder_time, paused_today=self.paused_today, pause_until_date=self.cfg.get("pause_until_date")):
                self._fire_reminder()
            else:
                # Quiet hours or paused: advance schedule cleanly without firing
                self._schedule_next_reminder()

        self._update_tray_title()

    def _schedule_next_reminder(self, minutes: int | None = None) -> None:
        delay = minutes if minutes is not None else int(self.cfg.get("interval_minutes", 45))
        self._next_reminder_time = self.reminders.next_reminder_time(dt.datetime.now(), delay)
        self._update_tray_title()

    def test_reminder(self) -> None:
        """Manually trigger reminder popup and animation immediately."""
        self._fire_reminder(ignore_quiet=True)

    def _dismiss_active_popup(self) -> None:
        if self.active_popup is not None:
            try:
                self.active_popup.dismiss()
            except Exception:
                pass
            self.active_popup = None

    def _fire_reminder(self, ignore_quiet: bool = False) -> None:
        now = dt.datetime.now()
        if not self.reminders.should_fire(
            now,
            paused_today=self.paused_today,
            ignore_quiet=ignore_quiet,
            pause_until_date=self.cfg.get("pause_until_date"),
        ):
            self._schedule_next_reminder()
            return

        # Advance next reminder immediately so overlapping ticks never double-fire
        self._schedule_next_reminder()

        if self.cfg.get("sound_enabled"):
            soundmod.play_reminder_sound(self.paths.cache_dir, self.cfg.get("sound_style", "droplet"))

        def show_popup() -> None:
            if not self.cfg.get("show_speech_bubble_in_overlay", True):
                return
            self._dismiss_active_popup()
            today_count = self.stats.get_today_count()
            goal = max(1, int(self.cfg.get("daily_goal_glasses", 8)))
            streak = self.stats.get_active_streak(goal)
            msg = self.reminders.get_reminder_message(today_count, goal, streak)

            if self.ui_backend == "qt":
                from water_buddy.ui.qt_overlay import QtReminderPopup

                self.active_popup = QtReminderPopup(
                    cfg=self.cfg,
                    anchor_rect=self.overlay.current_anchor_rect(),
                    headline=f"{self.cfg.get('character_name', 'Dripsy')} says hi",
                    message=msg,
                    today_count=today_count,
                    goal=goal,
                    streak=streak,
                    on_drink=self.handle_drink,
                    on_snooze=self.handle_snooze,
                    on_closed=lambda: setattr(self, "active_popup", None),
                )
                self.active_popup.show()
                self.active_popup.raise_()
            else:
                from water_buddy.ui.overlay import ReminderPopup

                self.active_popup = ReminderPopup(
                    self.root,
                    self.cfg,
                    msg,
                    on_drink=self.handle_drink,
                    on_snooze=self.handle_snooze,
                    anchor=self.overlay.current_anchor(),
                    today_count=today_count,
                    streak=streak,
                )

        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay":
            self.overlay.trigger_slide_in(on_ready_callback=show_popup)
        else:
            self.overlay.set_state("reminder")
            show_popup()

    # ------------------------------------------------------------------
    # User actions
    # ------------------------------------------------------------------
    def handle_drink(self, amount: int = 1) -> None:
        self._dismiss_active_popup()
        prev_count = self.stats.get_today_count()
        new_count = self.stats.log_drink(amount)
        goal = max(1, int(self.cfg.get("daily_goal_glasses", 8)))
        reached_goal_now = prev_count < goal <= new_count
        reaction = "goal_reached" if reached_goal_now else "drink"

        self._schedule_next_reminder()
        self._update_tray_title()

        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay":
            visible = self.overlay.isVisible() if self.ui_backend == "qt" else (self.overlay.win.state() != "withdrawn")
            if not visible:
                self.overlay.trigger_slide_in(on_ready_callback=lambda: self.overlay.set_state(reaction))
            else:
                self.overlay.set_state(reaction)
        else:
            self.overlay.set_state(reaction)

        if self.control_center_win is not None:
            self.control_center_win.update_dashboard()

    def handle_undo_drink(self) -> None:
        self.stats.undo_last_drink()
        self._update_tray_title()
        if self.ui_backend == "qt" and hasattr(self.overlay, "refresh_hydration"):
            self.overlay.refresh_hydration()
        if self.control_center_win is not None:
            self.control_center_win.update_dashboard()

    def handle_snooze(self) -> None:
        self._dismiss_active_popup()
        self._schedule_next_reminder(int(self.cfg.get("snooze_minutes", 10)))
        if self.cfg.get("overlay_mode", "slide_in_overlay") == "slide_in_overlay":
            visible = self.overlay.isVisible() if self.ui_backend == "qt" else (self.overlay.win.state() != "withdrawn")
            if not visible:
                self.overlay.trigger_slide_in(on_ready_callback=lambda: self.overlay.set_state("sleepy"))
            else:
                self.overlay.set_state("sleepy")
        else:
            self.overlay.set_state("sleepy")
        if self.control_center_win is not None:
            self.control_center_win.update_dashboard()

    def _toggle_pause(self, _icon: Any = None, _item: Any = None) -> None:
        self.paused_today = not self.paused_today
        self.cfg["pause_until_date"] = dt.date.today().isoformat() if self.paused_today else None
        self.config_store.save(self.cfg)
        self._update_tray_title()
        if self.control_center_win is not None:
            self.control_center_win.update_dashboard()

    def _save_position(self, x: int, y: int) -> None:
        self.cfg["character_x"] = int(x)
        self.cfg["character_y"] = int(y)
        self.config_store.save(self.cfg)

    # ------------------------------------------------------------------
    # Settings / Control Center
    # ------------------------------------------------------------------
    def open_settings(self) -> None:
        if self.ui_backend == "qt":
            from water_buddy.ui.control_center import ControlCenterWindow

            if self.control_center_win is None:
                self.control_center_win = ControlCenterWindow(self)
            else:
                self.control_center_win.load_data()
            self.control_center_win.show()
            self.control_center_win.raise_()
            self.control_center_win.activateWindow()
        else:
            from water_buddy.ui.settings import SettingsWindow

            SettingsWindow(self.root, self.cfg, on_save=self._apply_settings, on_test=self.test_reminder)

    def _apply_settings(self, new_cfg: dict[str, Any]) -> None:
        clean = self.config_store.save(new_cfg)
        self.cfg = clean
        self.reminders = ReminderScheduler(self.cfg)

        root_main = str(self.paths.root_main_path)
        self.startup_status = (
            startup.enable_startup(root_main)
            if self.cfg.get("start_with_windows")
            else startup.disable_startup()
        )
        if self.startup_status.state == "error":
            self.diagnostics.warning(self.startup_status.message)

        # Rebuild overlay cleanly so mode/color/accessory/scale take effect immediately
        self._dismiss_active_popup()
        if self.ui_backend == "qt":
            from water_buddy.ui.qt_overlay import QtCharacterOverlay

            if self.overlay is not None:
                self.overlay.destroy_overlay()
            self.overlay = QtCharacterOverlay(
                cfg=self.cfg,
                on_drink=self.handle_drink,
                on_snooze=self.handle_snooze,
                on_undo=self.handle_undo_drink,
                on_toggle_pause=self._toggle_pause,
                on_open_settings=self.open_settings,
                on_quit=self.quit_app,
                on_position_changed=self._save_position,
                get_status=self._get_timer_status_label,
                get_hydration_ratio=self._hydration_ratio,
                is_paused=lambda: self.paused_today,
            )
            if hasattr(self, "_qt_tray_snooze_act"):
                self._qt_tray_snooze_act.setText(f"Snooze {self.cfg.get('snooze_minutes', 10)} min")
        else:
            from water_buddy.ui.overlay import CharacterOverlay

            if self.overlay is not None:
                self.overlay.destroy()
            self.overlay = CharacterOverlay(
                self.root,
                self.cfg,
                on_drink=self.handle_drink,
                on_snooze=self.handle_snooze,
                on_open_settings=self.open_settings,
                on_quit=self.quit_app,
                on_position_changed=self._save_position,
                on_undo=self.handle_undo_drink,
                on_toggle_pause=self._toggle_pause,
            )

        self._last_tray_sig = None
        self._schedule_next_reminder()
        self._update_tray_title()

    # ------------------------------------------------------------------
    # Tray status & dynamic icon
    # ------------------------------------------------------------------
    def _update_tray_title(self) -> None:
        if not self.tray_icon:
            return
        count = self.stats.get_today_count()
        goal = max(1, int(self.cfg.get("daily_goal_glasses", 8)))
        status = self._get_timer_status_label()
        tooltip = f"Water Buddy ({count}/{goal})\n{status}"
        in_quiet = self._in_quiet_hours()
        sig = (count, goal, self.paused_today, in_quiet, self.cfg.get("character_color"), self.cfg.get("character_accessory"))

        if self.ui_backend == "qt":
            self.tray_icon.setToolTip(tooltip)
            if hasattr(self, "_qt_tray_status_act"):
                self._qt_tray_status_act.setText(status)
            if hasattr(self, "_qt_tray_pause_act"):
                self._qt_tray_pause_act.setText("Resume Reminders" if self.paused_today else "Pause Today")
            if sig != self._last_tray_sig:
                from PySide6.QtGui import QIcon
                from water_buddy.ui.widgets import pil_to_qpixmap

                img = character.render_tray_icon(
                    color=self.cfg.get("character_color", "#4CC3F7"),
                    size=64,
                    progress=min(1.0, count / float(goal)),
                    paused=self.paused_today,
                    quiet=in_quiet,
                    accessory=self.cfg.get("character_accessory", "leaf"),
                )
                icon = QIcon(pil_to_qpixmap(img))
                self.tray_icon.setIcon(icon)
                if not getattr(self, "_has_brand_icon", False):
                    self.qt_app.setWindowIcon(icon)
                self._last_tray_sig = sig
        else:
            try:
                self.tray_icon.title = tooltip
                if sig != self._last_tray_sig:
                    self.tray_icon.icon = character.render_tray_icon(
                        color=self.cfg.get("character_color", "#4CC3F7"),
                        size=64,
                        progress=min(1.0, count / float(goal)),
                        paused=self.paused_today,
                        quiet=in_quiet,
                        accessory=self.cfg.get("character_accessory", "leaf"),
                    )
                    self._last_tray_sig = sig
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Lifecycle & graceful shutdown
    # ------------------------------------------------------------------
    def _cleanup_resources(self) -> None:
        if self._tray_cleaned:
            return
        self._tray_cleaned = True

        if self._heartbeat_timer is not None:
            try:
                self._heartbeat_timer.stop()
            except Exception:
                pass

        if self._tk_heartbeat_job is not None and self.root is not None:
            try:
                self.root.after_cancel(self._tk_heartbeat_job)
            except Exception:
                pass

        self._dismiss_active_popup()

        if self.tray_icon is not None:
            try:
                if self.ui_backend == "qt":
                    self.tray_icon.hide()
                else:
                    self.tray_icon.stop()
            except Exception:
                pass

        if self.tray_thread is not None and self.tray_thread.is_alive():
            if self.tray_thread.ident != threading.current_thread().ident:
                try:
                    self.tray_thread.join(timeout=2.0)
                except Exception:
                    pass

        self.instance_lock.release()
        self.diagnostics.close()

    def cleanup_tray(self) -> None:
        """Backwards-compatible alias for clean teardown."""
        self._cleanup_resources()

    def quit_app(self) -> None:
        if self._exiting:
            return
        self._exiting = True
        self.diagnostics.info("Water Buddy shutting down cleanly.")

        if self.control_center_win is not None:
            try:
                if hasattr(self.control_center_win, "force_close"):
                    self.control_center_win.force_close()
                else:
                    self.control_center_win.close()
            except Exception:
                pass

        if self.overlay is not None:
            try:
                if hasattr(self.overlay, "destroy_overlay"):
                    self.overlay.destroy_overlay()
                else:
                    self.overlay.destroy()
            except Exception:
                pass

        self._cleanup_resources()

        if self.ui_backend == "qt" and self.qt_app is not None:
            self.qt_app.quit()
        elif self.root is not None:
            try:
                self.root.quit()
            except Exception:
                pass
            try:
                self.root.destroy()
            except Exception:
                pass

    def run(self) -> None:
        try:
            if self.ui_backend == "qt" and self.qt_app is not None:
                # Open the Control Center briefly on first launch if no tray icon is present
                if not self.tray_available:
                    self.open_settings()
                self.qt_app.exec()
            elif self.root is not None:
                self.root.mainloop()
        except (KeyboardInterrupt, SystemExit):
            pass
        except Exception as exc:
            self.logger.exception("Unhandled exception in mainloop: %s", exc)
        finally:
            self.quit_app()


if __name__ == "__main__":
    app = WaterBuddyApp()
    app.run()
