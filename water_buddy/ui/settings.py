"""Tkinter fallback settings dialog styled with the neutral Water Buddy v2 theme."""
from __future__ import annotations

import datetime as dt
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox

from water_buddy.graphics import character
from water_buddy.services import config as cfgmod
from water_buddy.ui.theme import build_palette


class SettingsWindow:
    def __init__(self, root, cfg, on_save, on_test=None):
        self.cfg = dict(cfg)
        self.on_save = on_save
        self.on_test = on_test
        pal = build_palette(cfg.get("theme_mode", "dark"), cfg.get("character_color", "#4CC3F7"))

        self.win = tk.Toplevel(root)
        self.win.title("Water Buddy - Settings")
        self.win.geometry("420x700")
        self.win.attributes("-topmost", True)
        self.win.resizable(False, False)
        self.win.configure(bg=pal.bg)

        card = tk.Frame(self.win, bg=pal.card_bg, highlightbackground=pal.border, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=14, pady=14)

        pad = {"padx": 16, "pady": (7, 2)}

        def label(text, size=9, weight="bold", color=pal.text):
            return tk.Label(card, text=text, bg=pal.card_bg, fg=color, font=("Segoe UI", size, weight))

        def spinbox(var, low, high, width=8):
            return tk.Spinbox(
                card,
                from_=low,
                to=high,
                textvariable=var,
                width=width,
                bg=pal.input_bg,
                fg=pal.text,
                buttonbackground=pal.card_alt,
                insertbackground=pal.text,
                relief="flat",
                highlightbackground=pal.border_strong,
                highlightthickness=1,
            )

        def checkbox(text, var):
            return tk.Checkbutton(
                card,
                text=text,
                variable=var,
                bg=pal.card_bg,
                fg=pal.text,
                activebackground=pal.card_bg,
                activeforeground=pal.text,
                selectcolor=pal.input_bg,
                highlightthickness=0,
                justify="left",
            )

        label("Schedule and goals", size=10, color=pal.accent).pack(anchor="w", padx=16, pady=(12, 2))

        label("Reminder interval (minutes)").pack(anchor="w", **pad)
        self.interval_var = tk.IntVar(value=cfg.get("interval_minutes", 45))
        spinbox(self.interval_var, 1, 240).pack(anchor="w", padx=16)

        label("Snooze length (minutes)").pack(anchor="w", **pad)
        self.snooze_var = tk.IntVar(value=cfg.get("snooze_minutes", 10))
        spinbox(self.snooze_var, 1, 60).pack(anchor="w", padx=16)

        label("Daily goal (glasses)").pack(anchor="w", **pad)
        self.goal_var = tk.IntVar(value=cfg.get("daily_goal_glasses", 8))
        spinbox(self.goal_var, 1, 50).pack(anchor="w", padx=16)

        self.sound_var = tk.BooleanVar(value=bool(cfg.get("sound_enabled", True)))
        checkbox("Play sound with reminder", self.sound_var).pack(anchor="w", padx=14, pady=(8, 2))

        self.startup_var = tk.BooleanVar(value=bool(cfg.get("start_with_windows", True)))
        checkbox("Start with Windows", self.startup_var).pack(anchor="w", padx=14, pady=2)

        self.quiet_var = tk.BooleanVar(value=bool(cfg.get("quiet_hours_enabled", True)))
        checkbox("Enable quiet hours (no reminders)", self.quiet_var).pack(anchor="w", padx=14, pady=2)

        qh_frame = tk.Frame(card, bg=pal.card_bg)
        qh_frame.pack(anchor="w", padx=16, pady=(4, 0))
        tk.Label(qh_frame, text="From", bg=pal.card_bg, fg=pal.text_muted).pack(side="left")
        self.quiet_start_var = tk.StringVar(value=cfg.get("quiet_hours_start", "23:00"))
        tk.Entry(
            qh_frame,
            textvariable=self.quiet_start_var,
            width=7,
            bg=pal.input_bg,
            fg=pal.text,
            insertbackground=pal.text,
            relief="flat",
            highlightbackground=pal.border_strong,
            highlightthickness=1,
        ).pack(side="left", padx=6)
        tk.Label(qh_frame, text="to", bg=pal.card_bg, fg=pal.text_muted).pack(side="left")
        self.quiet_end_var = tk.StringVar(value=cfg.get("quiet_hours_end", "07:00"))
        tk.Entry(
            qh_frame,
            textvariable=self.quiet_end_var,
            width=7,
            bg=pal.input_bg,
            fg=pal.text,
            insertbackground=pal.text,
            relief="flat",
            highlightbackground=pal.border_strong,
            highlightthickness=1,
        ).pack(side="left", padx=6)
        label("24-hour format (e.g., 23:00)", size=8, weight="normal", color=pal.text_dim).pack(anchor="w", padx=16, pady=(2, 6))

        tk.Frame(card, height=1, bg=pal.border).pack(fill="x", padx=16, pady=8)

        label("Mascot and display", size=10, color=pal.accent).pack(anchor="w", padx=16, pady=(2, 2))
        self.pet_mode_var = tk.BooleanVar(value=(cfg.get("overlay_mode") == "desktop_pet"))
        checkbox(
            "Always-on-top Desktop Pet\n(unchecked: slide-in on reminder only)",
            self.pet_mode_var,
        ).pack(anchor="w", padx=14, pady=4)

        label("Accessory").pack(anchor="w", **pad)
        self.accessory_var = tk.StringVar(value=cfg.get("character_accessory", "leaf"))
        acc_options = [aid for aid, _ in character.ACCESSORIES]
        opt = tk.OptionMenu(card, self.accessory_var, *acc_options)
        opt.configure(bg=pal.input_bg, fg=pal.text, activebackground=pal.card_alt, activeforeground=pal.text, highlightthickness=1, highlightbackground=pal.border_strong, relief="flat")
        opt["menu"].configure(bg=pal.card_bg, fg=pal.text)
        opt.pack(anchor="w", padx=16)

        label("Character source").pack(anchor="w", **pad)
        source_frame = tk.Frame(card, bg=pal.card_bg)
        source_frame.pack(anchor="w", padx=14)
        self.source_var = tk.StringVar(value=cfg.get("character_source", "default"))
        for text, val in (("Dripsy 2.0", "default"), ("Custom sprites", "custom")):
            tk.Radiobutton(
                source_frame,
                text=text,
                variable=self.source_var,
                value=val,
                bg=pal.card_bg,
                fg=pal.text,
                activebackground=pal.card_bg,
                activeforeground=pal.text,
                selectcolor=pal.input_bg,
                highlightthickness=0,
            ).pack(side="left", padx=(0, 10))

        path_frame = tk.Frame(card, bg=pal.card_bg)
        path_frame.pack(fill="x", padx=16, pady=(4, 2))
        self.custom_path_var = tk.StringVar(value=cfg.get("custom_sprites_path", "assets/custom"))
        tk.Entry(
            path_frame,
            textvariable=self.custom_path_var,
            bg=pal.input_bg,
            fg=pal.text,
            insertbackground=pal.text,
            relief="flat",
            highlightbackground=pal.border_strong,
            highlightthickness=1,
        ).pack(side="left", fill="x", expand=True)
        tk.Button(
            path_frame,
            text="Browse",
            bg=pal.card_alt,
            fg=pal.text,
            relief="flat",
            padx=10,
            pady=3,
            command=self._browse_folder,
        ).pack(side="left", padx=(6, 0))

        label("Slide-in speed (px/step)").pack(anchor="w", **pad)
        self.speed_var = tk.IntVar(value=cfg.get("slide_speed", 15))
        spinbox(self.speed_var, 5, 60).pack(anchor="w", padx=16)

        label("Mascot color").pack(anchor="w", **pad)
        color_frame = tk.Frame(card, bg=pal.card_bg)
        color_frame.pack(anchor="w", padx=16, pady=(2, 6))
        self.color_var = tk.StringVar(value=character.normalize_hex_color(cfg.get("character_color", "#4CC3F7")))
        self.color_preview = tk.Label(
            color_frame,
            bg=self.color_var.get(),
            width=4,
            highlightbackground=pal.border_strong,
            highlightthickness=1,
        )
        self.color_preview.pack(side="left")
        tk.Button(
            color_frame,
            text="Choose",
            bg=pal.card_alt,
            fg=pal.text,
            relief="flat",
            padx=10,
            pady=3,
            command=self._choose_color,
        ).pack(side="left", padx=8)

        actions = tk.Frame(card, bg=pal.card_bg)
        actions.pack(fill="x", padx=16, pady=(14, 14))
        if self.on_test:
            tk.Button(
                actions,
                text="Test reminder",
                bg=pal.card_alt,
                fg=pal.text,
                font=("Segoe UI", 9, "bold"),
                padx=14,
                pady=6,
                relief="flat",
                highlightbackground=pal.border_strong,
                highlightthickness=1,
                command=self._test_preview,
            ).pack(side="left")

        tk.Button(
            actions,
            text="Save settings",
            bg=pal.primary_bg,
            fg=pal.primary_ink,
            font=("Segoe UI", 9, "bold"),
            padx=18,
            pady=6,
            relief="flat",
            command=self._save,
        ).pack(side="right")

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
