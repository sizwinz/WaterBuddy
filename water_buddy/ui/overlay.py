"""Overlay windows: the always-on-top draggable character, slide transitions, and the reminder popup."""
import tkinter as tk
from PIL import ImageTk

from water_buddy.graphics.sprite_loader import load_animation_frames
from water_buddy.services import config as cfgmod
from water_buddy.services import data as datamod

TRANSPARENT_KEY = "#ff00ff"  # magic-pink key color; made invisible via -transparentcolor on Windows


class CharacterOverlay:
    def __init__(self, root, cfg, on_drink, on_snooze, on_open_settings, on_quit):
        self.root = root
        self.cfg = cfg
        self.on_drink = on_drink
        self.on_snooze = on_snooze
        self.on_open_settings = on_open_settings
        self.on_quit = on_quit

        self.size = int(140 * cfg.get("character_scale", 1.0))
        self.frames = load_animation_frames(cfg, self.size)
        self.state = "idle"
        self.frame_index = 0
        self._drag_data = {"x": 0, "y": 0}
        self._tk_frames_cache = {}
        self._anim_job = None
        self._slide_job = None
        self.mode = cfg.get("overlay_mode", "slide_in_overlay")
        self.slide_speed = cfg.get("slide_speed", 15)

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)          # no title bar / borders
        self.win.attributes("-topmost", True)     # always on top, like a desktop pet
        try:
            self.win.attributes("-transparentcolor", TRANSPARENT_KEY)  # Windows-only
        except tk.TclError:
            pass  # non-Windows: falls back to a solid magenta-ish backing instead of true transparency
        self.win.configure(bg=TRANSPARENT_KEY)

        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        x = cfg.get("character_x")
        y = cfg.get("character_y")
        if x is None or y is None:
            x = screen_w - self.size - 40
            y = screen_h - self.size - 100
        self.target_x = int(x)
        self.target_y = int(y)
        self.win.geometry(f"{self.size}x{self.size}+{self.target_x}+{self.target_y}")

        self.canvas = tk.Canvas(self.win, width=self.size, height=self.size,
                                 bg=TRANSPARENT_KEY, highlightthickness=0)
        self.canvas.pack()
        self.image_item = self.canvas.create_image(self.size // 2, self.size // 2, image=None)

        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)
        self.canvas.bind("<Button-3>", self._show_context_menu)

        self._build_context_menu()

        if self.mode == "slide_in_overlay":
            self.win.withdraw()  # Hidden by default in slide-in mode!
        else:
            self.win.deiconify()
            self.win.lift()
            self._animate()

    def _build_context_menu(self):
        self.menu = tk.Menu(self.win, tearoff=0)
        self.menu.add_command(label="I drank 1 Glass 💧", command=lambda: self.on_drink(1))
        self.menu.add_command(label="I drank 1 Bottle (500ml) 🍼", command=lambda: self.on_drink(2))
        self.menu.add_command(label=f"Snooze {self.cfg['snooze_minutes']} min", command=self.on_snooze)
        self.menu.add_separator()
        self.menu.add_command(label="Settings", command=self.on_open_settings)
        self.menu.add_command(label="Quit Water Buddy", command=self.on_quit)

    def _show_context_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _start_drag(self, event):
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y

    def _on_drag(self, event):
        dx = event.x - self._drag_data["x"]
        dy = event.y - self._drag_data["y"]
        x = self.win.winfo_x() + dx
        y = self.win.winfo_y() + dy
        self.win.geometry(f"+{x}+{y}")
        self.target_x = x
        self.target_y = y

    def _end_drag(self, _event):
        x, y = self.win.winfo_x(), self.win.winfo_y()
        self.target_x = x
        self.target_y = y
        self.cfg["character_x"] = x
        self.cfg["character_y"] = y
        cfgmod.save_config(self.cfg)

    def set_state(self, state):
        if state in self.frames and state != self.state:
            self.state = state
            self.frame_index = 0

    def _get_tk_frame(self, state, idx):
        key = (state, idx)
        if key not in self._tk_frames_cache:
            self._tk_frames_cache[key] = ImageTk.PhotoImage(self.frames[state][idx])
        return self._tk_frames_cache[key]

    def _animate(self):
        seq = self.frames.get(self.state, self.frames["idle"])
        if not seq:
            return
        img = self._get_tk_frame(self.state, self.frame_index % len(seq))
        self.canvas.itemconfig(self.image_item, image=img)
        self.frame_index += 1

        # In custom AI mode, let the "in" animation finish its entrance loop before switching to reminder
        if self.cfg.get("character_source") == "custom" and self.state == "in" and self.frame_index >= len(seq):
            self.set_state("reminder")
            if getattr(self, "_on_in_complete", None):
                cb = self._on_in_complete
                self._on_in_complete = None
                cb()

        # In custom AI mode, let the "out" animation finish its exit loop before withdrawing
        if self.cfg.get("character_source") == "custom" and self.state == "out" and self.frame_index >= len(seq):
            self._finish_slide_out()
            return

        # In slide_in_overlay mode, after celebrating or snoozing, slide out after 2 loops
        if self.mode == "slide_in_overlay" and self.state in ("happy", "sleepy") and self.frame_index >= len(seq) * 2:
            self.trigger_slide_out()
        # In desktop_pet mode, after drinking (happy), settle back to idle after 2 loops.
        # But when snoozing (sleepy), stay asleep (sleepy state) until the next reminder fires!
        elif self.mode != "slide_in_overlay" and self.state == "happy" and self.frame_index >= len(seq) * 2:
            self.state = "idle"
            self.frame_index = 0
            # Do NOT return! Continue below to schedule the next frame of idle animation!

        if self.cfg.get("character_source") == "custom":
            # For custom AI GIFs/video sequences (~15-25 FPS), use 40-60ms delay
            delay = 60 if self.state == "idle" else 40
        else:
            # For procedural vector sprites (~8 frames), use 120-180ms delay
            delay = 180 if self.state == "idle" else 120
        self._anim_job = self.win.after(delay, self._animate)

    def _finish_slide_out(self):
        self.win.withdraw()
        self.set_state("idle")
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except tk.TclError:
                pass
            self._anim_job = None
        if getattr(self, "_on_out_complete", None):
            cb = self._on_out_complete
            self._on_out_complete = None
            cb()

    def trigger_slide_in(self, on_ready_callback=None):
        """Slide the character onto the screen from the right side."""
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

        if self.cfg.get("character_source") == "custom":
            # For custom AI sprites, position at target_x right away so the entrance animation (in.gif) plays cleanly!
            self.win.geometry(f"{self.size}x{self.size}+{self.target_x}+{self.target_y}")
            self.win.deiconify()
            self.win.lift()
            if self._anim_job:
                try:
                    self.win.after_cancel(self._anim_job)
                except tk.TclError:
                    pass
            self._animate()
        else:
            self.win.geometry(f"{self.size}x{self.size}+{screen_w}+{self.target_y}")
            self.win.deiconify()
            self.win.lift()
            if self._anim_job:
                try:
                    self.win.after_cancel(self._anim_job)
                except tk.TclError:
                    pass
            self._animate()

            def step_in():
                curr_x = self.win.winfo_x()
                next_x = max(self.target_x, curr_x - self.slide_speed)
                self.win.geometry(f"{self.size}x{self.size}+{next_x}+{self.target_y}")
                if next_x > self.target_x:
                   self._slide_job = self.win.after(16, step_in)
                else:
                   if self.state == "in":
                       self.set_state("reminder")
                       if getattr(self, "_on_in_complete", None):
                           cb = self._on_in_complete
                           self._on_in_complete = None
                           cb()

            if self._slide_job:
                try:
                   self.win.after_cancel(self._slide_job)
                except tk.TclError:
                   pass
            step_in()

    def trigger_slide_out(self, on_complete_callback=None):
        """Slide the character off-screen back to the right side and withdraw."""
        if self.mode != "slide_in_overlay":
            self.set_state("idle")
            if on_complete_callback:
                on_complete_callback()
            return

        self.set_state("out")
        self._on_out_complete = on_complete_callback

        if self.cfg.get("character_source") == "custom":
            # Let the custom out GIF play its exit animation completely in place before withdrawing!
            pass
        else:
            screen_w = self.win.winfo_screenwidth()
            def step_out():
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

    def destroy(self):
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
    """Enhanced speech-bubble style popup with progress bar and quick volume buttons."""

    def __init__(self, root, cfg, message, on_drink, on_snooze):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="#ffffff")

        char_x = cfg.get("character_x") or 100
        char_y = cfg.get("character_y") or 100
        w, h = 300, 180
        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        x = min(max(0, char_x - w + 100), screen_w - w - 10)
        y = max(0, min(char_y - h - 10, screen_h - h - 10))
        self.win.geometry(f"{w}x{h}+{int(x)}+{int(y)}")

        frame = tk.Frame(self.win, bg="#ffffff", highlightbackground="#5DC2E8", highlightthickness=2)
        frame.pack(fill="both", expand=True, padx=2, pady=2)

        # Title with Streak Badge
        goal = max(1, cfg.get("daily_goal_glasses", 8))
        streak = datamod.get_streak(goal)
        title_text = f"🔥 {streak} Day Streak!" if streak > 0 else "💧 Hydration Time!"
        tk.Label(frame, text=title_text, bg="#ffffff", fg="#5DC2E8",
                 font=("Segoe UI", 10, "bold")).pack(pady=(10, 2))

        # Reminder Message
        tk.Label(frame, text=message, bg="#ffffff", fg="#333333",
                 font=("Segoe UI", 11, "bold"), wraplength=270, justify="center").pack(pady=(2, 6), padx=10)

        # Visual Progress Bar
        today_count = datamod.get_today_count()
        pct = min(100, int((today_count / goal) * 100))
        filled = int((pct / 100) * 14)
        bar = "█" * filled + "░" * (14 - filled)
        progress_text = f"[{bar}] {today_count}/{goal} ({pct}%)"
        tk.Label(frame, text=progress_text, bg="#ffffff", fg="#666666",
                 font=("Consolas", 9)).pack(pady=(0, 12))

        # Button Frame
        btn_frame = tk.Frame(frame, bg="#ffffff")
        btn_frame.pack(pady=(0, 10))

        tk.Button(btn_frame, text="+1 Glass 💧", bg="#5DC2E8", fg="white", relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=8, pady=4,
                  command=lambda: self._handle(lambda: on_drink(1))).pack(side="left", padx=4)
        tk.Button(btn_frame, text="+2 Bottle 🍼", bg="#2aa1d3", fg="white", relief="flat",
                  font=("Segoe UI", 9, "bold"), padx=8, pady=4,
                  command=lambda: self._handle(lambda: on_drink(2))).pack(side="left", padx=4)
        tk.Button(btn_frame, text="Snooze", bg="#e0e0e0", fg="#333333", relief="flat",
                  font=("Segoe UI", 9), padx=8, pady=4,
                  command=lambda: self._handle(on_snooze)).pack(side="left", padx=4)

        # Auto-snooze after 2 minutes
        self._auto_job = self.win.after(120000, lambda: self._handle(on_snooze))

    def _handle(self, callback):
        try:
            self.win.after_cancel(self._auto_job)
        except tk.TclError:
            pass
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        callback()
