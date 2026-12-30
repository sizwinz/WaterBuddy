"""Tkinter fallback overlay windows (used only when PySide6 is unavailable)."""
from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from PIL import ImageTk

from water_buddy.graphics import character
from water_buddy.graphics.sprite_loader import load_animation_bank
from water_buddy.services import config as cfgmod
from water_buddy.services import data as datamod

TRANSPARENT_KEY = "#ff00ff"  # Windows-only chroma key via -transparentcolor

_ACTIVE_POPUP: ReminderPopup | None = None


def _clamp_pos(win: tk.Toplevel, x: int, y: int, w: int, h: int) -> tuple[int, int]:
    sw = max(w, win.winfo_screenwidth())
    sh = max(h, win.winfo_screenheight())
    return (max(0, min(int(x), sw - w)), max(0, min(int(y), sh - h)))


class CharacterOverlay:
    def __init__(
        self,
        root: tk.Misc,
        cfg: dict[str, Any],
        on_drink: Callable[[int], None],
        on_snooze: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_quit: Callable[[], None],
        on_position_changed: Callable[[int, int], None] | None = None,
        on_undo: Callable[[], None] | None = None,
        on_toggle_pause: Callable[[], None] | None = None,
    ):
        self.root = root
        self.cfg = cfg
        self.on_drink = on_drink
        self.on_snooze = on_snooze
        self.on_open_settings = on_open_settings
        self.on_quit = on_quit
        self.on_position_changed = on_position_changed
        self.on_undo = on_undo
        self.on_toggle_pause = on_toggle_pause

        self.size = int(148 * float(cfg.get("character_scale", 1.0)))
        self.bank = load_animation_bank(cfg, self.size, binary_alpha=True)
        self.frames = self.bank.frames
        self.durations_ms = self.bank.durations_ms
        self.state = "idle"
        self.frame_index = 0
        self._drag_data = {"x": 0, "y": 0}
        self._tk_frames_cache: dict[tuple[str, int], ImageTk.PhotoImage] = {}
        self._anim_job = None
        self._slide_job = None
        self._on_in_complete: Callable[[], None] | None = None
        self._on_out_complete: Callable[[], None] | None = None
        self.mode = cfg.get("overlay_mode", "slide_in_overlay")
        self.slide_speed = max(5, int(cfg.get("slide_speed", 15)))

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-transparentcolor", TRANSPARENT_KEY)
        except tk.TclError:
            pass
        self.win.configure(bg=TRANSPARENT_KEY)

        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        raw_x = cfg.get("character_x")
        raw_y = cfg.get("character_y")
        if raw_x is None or raw_y is None:
            raw_x = sw - self.size - 40
            raw_y = sh - self.size - 96
        self.target_x, self.target_y = _clamp_pos(self.win, int(raw_x), int(raw_y), self.size, self.size)
        self.win.geometry(f"{self.size}x{self.size}+{self.target_x}+{self.target_y}")

        self.canvas = tk.Canvas(
            self.win,
            width=self.size,
            height=self.size,
            bg=TRANSPARENT_KEY,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.image_item = self.canvas.create_image(self.size // 2, self.size // 2, image=None)

        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Button-3>", self._show_context_menu)
        self.canvas.bind("<Double-Button-1>", lambda _e: self.on_open_settings())

        self._build_context_menu()

        if self.mode == "slide_in_overlay":
            self.win.withdraw()
        else:
            self.win.deiconify()
            self.win.lift()
            self._animate()

    def _build_context_menu(self) -> None:
        glass_ml = int(self.cfg.get("glass_ml", 250))
        bottle_ml = int(self.cfg.get("bottle_ml", 500))
        bottle_glasses = max(1, int(round(bottle_ml / max(1, glass_ml))))
        self.menu = tk.Menu(self.win, tearoff=0)
        self.menu.add_command(label=f"Log 1 Glass ({glass_ml} ml)", command=lambda: self.on_drink(1))
        self.menu.add_command(label=f"Log 1 Bottle ({bottle_ml} ml)", command=lambda: self.on_drink(bottle_glasses))
        if self.on_undo:
            self.menu.add_command(label="Undo Last Drink", command=self.on_undo)
        self.menu.add_command(label=f"Snooze {self.cfg.get('snooze_minutes', 10)} min", command=self.on_snooze)
        if self.on_toggle_pause:
            self.menu.add_command(label="Pause / Resume Today", command=self.on_toggle_pause)
        self.menu.add_separator()
        self.menu.add_command(label="Settings", command=self.on_open_settings)
        self.menu.add_command(label="Quit Water Buddy", command=self.on_quit)

    def _show_context_menu(self, event: tk.Event) -> None:
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y

    def _on_drag(self, event: tk.Event) -> None:
        dx = event.x - self._drag_data["x"]
        dy = event.y - self._drag_data["y"]
        x, y = _clamp_pos(
            self.win,
            self.win.winfo_x() + dx,
            self.win.winfo_y() + dy,
            self.size,
            self.size,
        )
        self.win.geometry(f"+{x}+{y}")
        self.target_x = x
        self.target_y = y

    def _end_drag(self, _event: tk.Event) -> None:
        x, y = self.win.winfo_x(), self.win.winfo_y()
        self.target_x, self.target_y = _clamp_pos(self.win, x, y, self.size, self.size)
        if self.on_position_changed:
            self.on_position_changed(self.target_x, self.target_y)
        else:
            self.cfg["character_x"] = self.target_x
            self.cfg["character_y"] = self.target_y
            cfgmod.save_config(self.cfg)

    def current_anchor(self) -> tuple[int, int, int, int]:
        return (self.target_x, self.target_y, self.size, self.size)

    def set_state(self, state: str) -> None:
        if state in self.frames and state != self.state:
            self.state = state
            self.frame_index = 0

    def _get_tk_frame(self, state: str, idx: int) -> ImageTk.PhotoImage:
        key = (state, idx)
        if key not in self._tk_frames_cache:
            self._tk_frames_cache[key] = ImageTk.PhotoImage(self.frames[state][idx])
        return self._tk_frames_cache[key]

    def _frame_delay_ms(self, state: str, idx: int) -> int:
        durs = self.durations_ms.get(state)
        if durs:
            return max(25, min(250, durs[idx % len(durs)]))
        fps = character.STATE_FPS.get(state, 15)
        return max(30, int(round(1000.0 / max(1, fps))))

    def _animate(self) -> None:
        seq = self.frames.get(self.state) or self.frames.get("idle")
        if not seq:
            return
        idx = self.frame_index % len(seq)
        img = self._get_tk_frame(self.state, idx)
        self.canvas.itemconfig(self.image_item, image=img)
        delay = self._frame_delay_ms(self.state, idx)
        self.frame_index += 1

        if self.bank.source == "custom" and self.state == "in" and self.frame_index >= len(seq):
            self.set_state("reminder")
            if self._on_in_complete:
                cb = self._on_in_complete
                self._on_in_complete = None
                cb()

        if self.bank.source == "custom" and self.state == "out" and self.frame_index >= len(seq):
            self._finish_slide_out()
            return

        if self.mode == "slide_in_overlay" and self.state in ("happy", "drink", "goal_reached", "sleepy") and self.frame_index >= len(seq) * 2:
            self.trigger_slide_out()
            return
        elif self.mode != "slide_in_overlay" and self.state in ("happy", "drink", "goal_reached") and self.frame_index >= len(seq) * 2:
            self.state = "idle"
            self.frame_index = 0

        self._anim_job = self.win.after(delay, self._animate)

    def _finish_slide_out(self) -> None:
        self.win.withdraw()
        self.set_state("idle")
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except tk.TclError:
                pass
            self._anim_job = None
        if self._on_out_complete:
            cb = self._on_out_complete
            self._on_out_complete = None
            cb()

    def trigger_slide_in(self, on_ready_callback: Callable[[], None] | None = None) -> None:
        if self.mode != "slide_in_overlay":
            self.win.deiconify()
            self.win.lift()
            self.set_state("reminder")
            if on_ready_callback:
                on_ready_callback()
            return

        screen_w = self.win.winfo_screenwidth()
        self.set_state("in")
        self._on_in_complete = on_ready_callback

        if self.bank.source == "custom":
            self.win.geometry(f"{self.size}x{self.size}+{self.target_x}+{self.target_y}")
            self.win.deiconify()
            self.win.lift()
            if self._anim_job:
                try:
                    self.win.after_cancel(self._anim_job)
                except tk.TclError:
                    pass
            self._animate()
            return

        self.win.geometry(f"{self.size}x{self.size}+{screen_w}+{self.target_y}")
        self.win.deiconify()
        self.win.lift()
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except tk.TclError:
                pass
        self._animate()

        def step_in() -> None:
            curr_x = self.win.winfo_x()
            next_x = max(self.target_x, curr_x - self.slide_speed)
            self.win.geometry(f"{self.size}x{self.size}+{next_x}+{self.target_y}")
            if next_x > self.target_x:
                self._slide_job = self.win.after(16, step_in)
            elif self.state == "in":
                self.set_state("reminder")
                if self._on_in_complete:
                    cb = self._on_in_complete
                    self._on_in_complete = None
                    cb()

        if self._slide_job:
            try:
                self.win.after_cancel(self._slide_job)
            except tk.TclError:
                pass
        step_in()

    def trigger_slide_out(self, on_complete_callback: Callable[[], None] | None = None) -> None:
        if self.mode != "slide_in_overlay":
            self.set_state("idle")
            if on_complete_callback:
                on_complete_callback()
            return

        self.set_state("out")
        self._on_out_complete = on_complete_callback
        if self.bank.source == "custom":
            return

        screen_w = self.win.winfo_screenwidth()

        def step_out() -> None:
            curr_x = self.win.winfo_x()
            next_x = curr_x + self.slide_speed
            self.win.geometry(f"{self.size}x{self.size}+{next_x}+{self.target_y}")
            if next_x < screen_w:
                self._slide_job = self.win.after(16, step_out)
            else:
                self._finish_slide_out()

        if self._slide_job:
            try:
                self.win.after_cancel(self._slide_job)
            except tk.TclError:
                pass
        step_out()

    def destroy(self) -> None:
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except tk.TclError:
                pass
        if self._slide_job:
            try:
                self.win.after_cancel(self._slide_job)
            except tk.TclError:
                pass
        try:
            self.win.destroy()
        except tk.TclError:
            pass


class ReminderPopup:
    """Clean, emoji-free speech-bubble reminder popup (single active instance)."""

    def __init__(
        self,
        root: tk.Misc,
        cfg: dict[str, Any],
        message: str,
        on_drink: Callable[[int], None],
        on_snooze: Callable[[], None],
        anchor: tuple[int, int, int, int] | None = None,
        today_count: int | None = None,
        streak: int | None = None,
    ):
        global _ACTIVE_POPUP
        if _ACTIVE_POPUP is not None:
            _ACTIVE_POPUP.dismiss()
        _ACTIVE_POPUP = self

        from water_buddy.ui.theme import build_palette

        pal = build_palette(cfg.get("theme_mode", "dark"), cfg.get("character_color", "#4CC3F7"))
        bg = pal.card_bg
        fg = pal.text
        muted = pal.text_muted
        accent = pal.accent
        btn_sec_bg = pal.card_alt
        btn_sec_fg = pal.text
        btn_pri_bg = pal.primary_bg
        btn_pri_fg = pal.primary_ink

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=bg)

        w, h = 316, 178
        if anchor is not None:
            char_x, char_y, char_w, _char_h = anchor
        else:
            raw_x = cfg.get("character_x")
            raw_y = cfg.get("character_y")
            char_x = int(raw_x) if raw_x is not None else self.win.winfo_screenwidth() - 190
            char_y = int(raw_y) if raw_y is not None else self.win.winfo_screenheight() - 250
            char_w = 148

        x, y = _clamp_pos(self.win, char_x - w + char_w // 2 + 40, char_y - h - 10, w, h)
        self.win.geometry(f"{w}x{h}+{x}+{y}")

        frame = tk.Frame(self.win, bg=bg, highlightbackground=pal.border_strong, highlightthickness=1)
        frame.pack(fill="both", expand=True)

        goal = max(1, int(cfg.get("daily_goal_glasses", 8)))
        count_val = datamod.get_today_count() if today_count is None else int(today_count)
        streak_val = datamod.get_streak(goal) if streak is None else int(streak)
        title_text = f"Hydration reminder / {streak_val}d streak" if streak_val > 0 else "Hydration reminder"
        tk.Label(frame, text=title_text, bg=bg, fg=pal.success if streak_val > 0 else pal.text_muted,
                 font=("Segoe UI", 9, "bold")).pack(pady=(14, 4), padx=16, anchor="w")

        tk.Label(frame, text=message, bg=bg, fg=fg,
                 font=("Segoe UI", 11, "bold"), wraplength=280, justify="left", anchor="w").pack(fill="x", pady=(0, 8), padx=16)

        pct = min(100, int(round((count_val / float(goal)) * 100)))
        bar_canvas = tk.Canvas(frame, width=282, height=6, bg=bg, highlightthickness=0)
        bar_canvas.pack(pady=(0, 5), padx=16)
        bar_canvas.create_rectangle(0, 0, 282, 6, fill=btn_sec_bg, width=0)
        fill_w = int(282 * pct / 100.0)
        if fill_w > 0:
            bar_canvas.create_rectangle(0, 0, fill_w, 6, fill=accent if pct < 100 else pal.success, width=0)

        glass_ml = int(cfg.get("glass_ml", 250))
        bottle_ml = int(cfg.get("bottle_ml", 500))
        bottle_glasses = max(1, int(round(bottle_ml / max(1, glass_ml))))
        tk.Label(frame, text=f"{count_val} of {goal} glasses ({count_val * glass_ml:,} ml)  /  {pct}%",
                 bg=bg, fg=muted, font=("Segoe UI", 8), anchor="w").pack(fill="x", padx=16, pady=(0, 12))

        btn_frame = tk.Frame(frame, bg=bg)
        btn_frame.pack(fill="x", padx=16, pady=(0, 12))
        tk.Button(btn_frame, text="+1 Glass", bg=btn_pri_bg, fg=btn_pri_fg, relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=12, pady=5,
                  command=lambda: self._handle(lambda: on_drink(1))).pack(side="left")
        tk.Button(btn_frame, text=f"+{bottle_glasses} Bottle", bg=btn_sec_bg, fg=btn_sec_fg, relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=12, pady=5,
                  command=lambda: self._handle(lambda: on_drink(bottle_glasses))).pack(side="left", padx=(8, 0))
        tk.Button(btn_frame, text="Snooze", bg=bg, fg=muted, relief="flat",
                  font=("Segoe UI", 9), padx=10, pady=5,
                  command=lambda: self._handle(on_snooze)).pack(side="right")

        auto_ms = max(15, int(cfg.get("auto_snooze_seconds", 120))) * 1000
        self._auto_job = self.win.after(auto_ms, lambda: self._handle(on_snooze))

    def dismiss(self) -> None:
        global _ACTIVE_POPUP
        if _ACTIVE_POPUP is self:
            _ACTIVE_POPUP = None
        try:
            self.win.after_cancel(self._auto_job)
        except tk.TclError:
            pass
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def _handle(self, callback: Callable[[], None]) -> None:
        self.dismiss()
        callback()
