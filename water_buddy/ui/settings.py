"""Tkinter fallback settings dialog (used only when PySide6 is unavailable)."""
from __future__ import annotations

import datetime as dt
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox

from water_buddy.graphics import character
from water_buddy.services import config as cfgmod


class SettingsWindow:
    def __init__(self, root, cfg, on_save, on_test=None):
        self.cfg = dict(cfg)
        self.on_save = on_save
        self.on_test = on_test
        self.win = tk.Toplevel(root)
        self.win.title("Water Buddy — Settings")
        self.win.geometry("410x700")
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)

        pad = {"padx": 14, "pady": 4}

        tk.Label(self.win, text="Schedule & Goals", font=("Segoe UI", 10, "bold"), fg="#0284C7").pack(anchor="w", padx=14, pady=(10, 2))

        tk.Label(self.win, text="Reminder interval (minutes)", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        self.interval_var = tk.IntVar(value=cfg.get("interval_minutes", 45))
        tk.Spinbox(self.win, from_=1, to=240, textvariable=self.interval_var, width=8).pack(anchor="w", padx=14)

        tk.Label(self.win, text="Snooze length (minutes)", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        self.snooze_var = tk.IntVar(value=cfg.get("snooze_minutes", 10))
        tk.Spinbox(self.win, from_=1, to=60, textvariable=self.snooze_var, width=8).pack(anchor="w", padx=14)

        tk.Label(self.win, text="Daily goal (glasses)", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        self.goal_var = tk.IntVar(value=cfg.get("daily_goal_glasses", 8))
        tk.Spinbox(self.win, from_=1, to=50, textvariable=self.goal_var, width=8).pack(anchor="w", padx=14)

        self.sound_var = tk.BooleanVar(value=bool(cfg.get("sound_enabled", True)))
        tk.Checkbutton(self.win, text="Play sound with reminder", variable=self.sound_var).pack(anchor="w", **pad)

        self.startup_var = tk.BooleanVar(value=bool(cfg.get("start_with_windows", True)))
        tk.Checkbutton(self.win, text="Start with Windows", variable=self.startup_var).pack(anchor="w", **pad)

        self.quiet_var = tk.BooleanVar(value=bool(cfg.get("quiet_hours_enabled", True)))
        tk.Checkbutton(self.win, text="Enable quiet hours (no reminders)", variable=self.quiet_var).pack(anchor="w", **pad)

        qh_frame = tk.Frame(self.win)
        qh_frame.pack(anchor="w", padx=14)
        tk.Label(qh_frame, text="From").pack(side="left")
        self.quiet_start_var = tk.StringVar(value=cfg.get("quiet_hours_start", "23:00"))
        tk.Entry(qh_frame, textvariable=self.quiet_start_var, width=6).pack(side="left", padx=4)
        tk.Label(qh_frame, text="To").pack(side="left")
        self.quiet_end_var = tk.StringVar(value=cfg.get("quiet_hours_end", "07:00"))
        tk.Entry(qh_frame, textvariable=self.quiet_end_var, width=6).pack(side="left", padx=4)
        tk.Label(self.win, text="(24h format, e.g. 23:00)", fg="#64748B", font=("Segoe UI", 8)).pack(anchor="w", padx=14)

        tk.Frame(self.win, height=1, bg="#dddddd").pack(fill="x", padx=14, pady=8)

        tk.Label(self.win, text="Mascot & Display Mode", font=("Segoe UI", 10, "bold"), fg="#0284C7").pack(anchor="w", **pad)
        self.pet_mode_var = tk.BooleanVar(value=(cfg.get("overlay_mode") == "desktop_pet"))
        tk.Checkbutton(
            self.win,
            text="Always-on-top Desktop Pet (stay visible)\n[Uncheck for Slide-in only on reminder]",
            variable=self.pet_mode_var,
            justify="left",
        ).pack(anchor="w", **pad)

        tk.Label(self.win, text="Accessory", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        self.accessory_var = tk.StringVar(value=cfg.get("character_accessory", "leaf"))
        acc_options = [aid for aid, _ in character.ACCESSORIES]
        tk.OptionMenu(self.win, self.accessory_var, *acc_options).pack(anchor="w", padx=14)

        tk.Label(self.win, text="Character Source", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        source_frame = tk.Frame(self.win)
        source_frame.pack(anchor="w", padx=14)
        self.source_var = tk.StringVar(value=cfg.get("character_source", "default"))
        tk.Radiobutton(source_frame, text="Dripsy 2.0", variable=self.source_var, value="default").pack(side="left")
        tk.Radiobutton(source_frame, text="Custom Sprites", variable=self.source_var, value="custom").pack(side="left", padx=8)

        path_frame = tk.Frame(self.win)
        path_frame.pack(anchor="w", padx=14, pady=2)
        tk.Label(path_frame, text="Folder:").pack(side="left")
        self.custom_path_var = tk.StringVar(value=cfg.get("custom_sprites_path", "assets/custom"))
        tk.Entry(path_frame, textvariable=self.custom_path_var, width=22).pack(side="left", padx=4)
        tk.Button(path_frame, text="Browse...", command=self._browse_folder, padx=4).pack(side="left")

        tk.Label(self.win, text="Slide-in Speed (px/step)", font=("Segoe UI", 9)).pack(anchor="w", **pad)
        self.speed_var = tk.IntVar(value=cfg.get("slide_speed", 15))
        tk.Spinbox(self.win, from_=5, to=60, textvariable=self.speed_var, width=6).pack(anchor="w", padx=14)

        tk.Label(self.win, text="Mascot Color", font=("Segoe UI", 9, "bold")).pack(anchor="w", **pad)
        color_frame = tk.Frame(self.win)
        color_frame.pack(anchor="w", padx=14)
        self.color_var = tk.StringVar(value=character.normalize_hex_color(cfg.get("character_color", "#4CC3F7")))
        self.color_preview = tk.Label(color_frame, bg=self.color_var.get(), width=4)
        self.color_preview.pack(side="left")
        tk.Button(color_frame, text="Choose...", command=self._choose_color).pack(side="left", padx=8)

        if self.on_test:
            tk.Button(
                self.win, text="Test Reminder & Animation", bg="#F59E0B", fg="white",
                font=("Segoe UI", 10, "bold"), padx=16, pady=6, relief="flat",
                command=self._test_preview,
            ).pack(pady=(14, 4))

        tk.Button(
            self.win, text="Save Settings", bg="#0284C7", fg="white",
            font=("Segoe UI", 10, "bold"), padx=20, pady=6, relief="flat",
            command=self._save,
        ).pack(pady=(6, 16))

    def _browse_folder(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.custom_path_var.get())
        if folder:
            self.custom_path_var.set(folder)

    def _choose_color(self) -> None:
        color = colorchooser.askcolor(color=self.color_var.get())[1]
        if color:
            self.color_var.set(color)
            self.color_preview.configure(bg=color)

    def _test_preview(self) -> None:
        if self._save(close=False) and self.on_test:
            self.on_test()

    def _save(self, close: bool = True) -> bool:
        qs = self.quiet_start_var.get().strip()
        qe = self.quiet_end_var.get().strip()
        if self.quiet_var.get():
            try:
                dt.datetime.strptime(qs, "%H:%M")
                dt.datetime.strptime(qe, "%H:%M")
            except ValueError:
                messagebox.showerror("Validation Error", "Quiet hours must be in HH:MM (24-hour) format.")
                return False

        try:
            self.cfg["interval_minutes"] = max(1, int(self.interval_var.get()))
            self.cfg["snooze_minutes"] = max(1, int(self.snooze_var.get()))
            self.cfg["daily_goal_glasses"] = max(1, int(self.goal_var.get()))
            self.cfg["slide_speed"] = max(5, int(self.speed_var.get()))
        except (tk.TclError, ValueError):
            pass

        self.cfg["sound_enabled"] = self.sound_var.get()
        self.cfg["start_with_windows"] = self.startup_var.get()
        self.cfg["quiet_hours_enabled"] = self.quiet_var.get()
        self.cfg["quiet_hours_start"] = qs
        self.cfg["quiet_hours_end"] = qe
        self.cfg["character_color"] = character.normalize_hex_color(self.color_var.get())
        self.cfg["character_accessory"] = self.accessory_var.get()
        self.cfg["overlay_mode"] = "desktop_pet" if self.pet_mode_var.get() else "slide_in_overlay"
        self.cfg["character_source"] = self.source_var.get()
        self.cfg["custom_sprites_path"] = self.custom_path_var.get().strip() or "assets/custom"
        cfgmod.save_config(self.cfg)
        self.on_save(self.cfg)
        if close:
            self.win.destroy()
        return True
