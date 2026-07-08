# Water Buddy

A customizable, animated desktop hydration companion ("Dripsy") that floats on your desktop, reminds you to drink water on a smart schedule, and supports Custom AI-Generated Avatars.

<p align="center">
  <img src="assets/screenshots/mascot_standing.png" width="120" alt="Standing Mascot" />
  <img src="assets/screenshots/mascot_drinking.png" width="120" alt="Drinking Mascot" />
  <img src="assets/screenshots/mascot_sitting.png" width="120" alt="Sitting Mascot" />
</p>

---

## Overview

Water Buddy sits unobtrusively on your desktop or slides in from the screen edge when it is time to hydrate. With built-in tracking, customizable reminder intervals, and a live countdown tracker in your system tray, staying hydrated while coding or working has never been easier.

<p align="center">
  <img src="assets/screenshots/reminder_popup.png" width="400" alt="Reminder Popup" />
  <img src="assets/screenshots/settings_window.png" width="300" alt="Settings Window" />
</p>

---

## Features

- **Two Display Modes**:
  - **Slide-in Overlay (Default)**: Keeps your screen clean while working. When a reminder is due, your buddy slides smoothly onto the screen, delivers a popup alert, celebrates when you log a drink, and slides back out.
  - **Always-on-Top Desktop Pet**: Stays permanently visible on your screen like a Shimeji companion. When snoozed, the pet dozes off (`sleepy` animation) on your desktop until the next reminder fires.
- **Custom AI Sprites Engine**: Switch from default vector graphics to your own custom animated GIFs or sprite sheets. Bring any character to life with dedicated animations for entrance, exit, drinking, snoozing, idling, and reminding.
- **Live System Tray Countdown**: Check the exact time remaining until your next reminder by hovering over or right-clicking the Water Buddy icon in your Windows taskbar (e.g., `Next Reminder: in 14m 20s (at 3:45 PM)`).
- **Daily Goals & Streak Tracking**: Track daily hydration targets (default 8 glasses). Each successful day builds your consecutive streak badge.
- **Smart Scheduling**:
  - **Quiet Hours**: Mute reminders overnight (default 23:00–07:00), fully configurable.
  - **Auto-Snooze**: Unanswered popups automatically snooze after 2 minutes so they do not block your screen.
  - **Pause Today**: One-click silence from the system tray when you are in meetings or presentations.
- **Zero-Configuration Startup**: Optional silent auto-launch with Windows boot via user registry (no administrator rights required).
- **100% Offline & Private**: Built entirely with Python, Tkinter, and Pillow. No external telemetry or cloud dependencies.

---

## Installation & Setup

### Requirements
- Windows 10 or 11 (required for transparent canvas keying via `-transparentcolor`).
- Python 3.10+

### Quick Start
1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/WaterBuddy.git
   cd WaterBuddy
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python main.py
   ```
   *(Note: The first run automatically creates your configurations and stats files in your user data directory).*

### User Data Location

Water Buddy stores personal settings and hydration stats in your Windows user profile:

- Settings: `%APPDATA%/WaterBuddy/config.json`
- Stats: `%APPDATA%/WaterBuddy/stats.json`
- Logs: `%LOCALAPPDATA%/WaterBuddy/logs/waterbuddy.log`

If older root-level `config.json` or `stats.json` files exist from development builds, Water Buddy copies them into the app-data folder on first launch and leaves the originals untouched.

### Running Silently in Background
To run Water Buddy without keeping a terminal console window open, use `pythonw`:
```bash
pythonw main.py
```

---

## Custom AI Sprites Mode

Replace the default vector droplet with your own anime mascot, 3D robot, or custom pet using our built-in custom asset loader.

1. Read our step-by-step AI prompt engineering guide in **[`assets/custom/AI_PROMPTS_GUIDE.md`](assets/custom/AI_PROMPTS_GUIDE.md)** for generating sprites with Midjourney, DALL-E 3, Luma Dream Machine, or Kling AI.
2. Place your animated GIFs or image sequences into the appropriate directories inside `assets/custom/`:
   ```
   assets/custom/
     ├── in/        # Entrance animation
     ├── out/       # Exit animation
     ├── idle/      # Floating / blinking loop
     ├── happy/     # Drinking celebration (+1 / +2 glasses)
     ├── sleepy/    # Snoozed / sleeping animation
     └── reminder/  # Hydration alert loop
   ```
3. **Automated Optimization**: Run our bundled optimizer utility to resize heavy GIFs or clean up transparent backgrounds:
   ```bash
   python assets/custom/optimize_sprites.py
   ```
4. Open **Settings** from the tray icon or right-click menu, select **Custom AI Sprites**, and click **Save**.

---

## Project Architecture

```
WaterBuddy/
  ├── main.py                     # Root entry point
  ├── requirements.txt            # Package dependencies (Pillow, pystray)
  ├── config.example.json         # Example configuration schema
  ├── water_buddy/
  │     ├── main.py               # App lifecycle, tray icon menu, countdown tracker
  │     ├── ui/
  │     │     ├── overlay.py      # Character animation loop, dragging, speech bubbles
  │     │     └── settings.py     # Settings window UI & validation
  │     ├── graphics/
  │     │     ├── character.py    # Runtime procedural Pillow vector renderer
  │     │     └── sprite_loader.py# Custom sprite / GIF frame extraction & keying
  │     └── services/
  │           ├── config.py       # Config JSON file management
  │           ├── data.py         # Daily drink stats & streak calculator
  │           └── startup.py      # Windows Run registry integration
  └── assets/
        ├── custom/               # Sample AI sprites & optimization tools
        └── screenshots/          # Documentation images
```

---

## Running Tests

Water Buddy includes unit coverage for storage migration, safe JSON writes, stats, reminders, startup command construction, and sprite fallback behavior:

```bash
python -m unittest discover -s tests -v
```

The tests use temporary directories for config and stats. They do not mutate your real Water Buddy data.

---

## License
This project is licensed under the MIT License - see the [`LICENSE`](LICENSE) file for details.
