# Water Buddy v2.0

A redesigned, robust desktop hydration companion starring **Dripsy 2.0** — a custom procedural animated mascot with true 32-bit transparency, squash-and-stretch physics, live internal water fill, swappable accessories, and a modern 5-tab PySide6 Control Center.

<p align="center">
  <img src="assets/screenshots/dripsy_2_showcase.png" width="760" alt="Dripsy 2.0 Animation & Accessory Showcase" />
</p>

---

## What's New in v2.0

- **All-New Original Character Rig (`Dripsy 2.0`)**:
  - Smooth cubic-Bezier mochi-droplet silhouette rendered with supersampled anti-aliasing.
  - **8 Expressive Animation States**: `idle`, `happy`, `drink`, `reminder`, `sleepy`, `in`, `out`, and `goal_reached` — complete with natural blinking, secondary tip sway, articulated stubby arms & feet, props (water glass & ringing bell), and rising particles (hearts, sparkles, droplets, Zzz, confetti).
  - **Live Internal Hydration Level**: Water gently sloshes inside Dripsy's tummy reflecting your actual daily goal progress.
  - **7 Curated Color Palettes & 6 Swappable Accessories**: Sprout Leaf, Round Glasses, Star Crown, Cozy Beanie, Headphones, or Classic Clean — plus custom hex colors.
  - **Dynamic System Tray Icon**: Crisp Dripsy icon wrapped in a live circular hydration progress ring (with status dot for pause / quiet hours).
- **Unified Pure-Qt Overlay Architecture (with Tkinter Fallback)**:
  - Runs on a **single PySide6 event loop** when installed — zero competing GUI loops, zero 100 Hz polling burn.
  - **True 32-bit RGBA translucent overlay** (`WA_TranslucentBackground`) — no magenta chroma-key fringes, crisp soft shadows, and smooth cubic ease-out slide-in / slide-out.
  - Modern floating reminder speech bubble with custom vector icon (zero emoji tofu boxes), single-instance guard, smart monitor-edge clamping, and auto-snooze countdown bar.
  - Graceful fallback to the upgraded Tkinter backend when PySide6 is not installed (or with `--ui tk`).
- **Redesigned 5-Tab Control Center** (Dark & Light modes, dynamic accent matching your mascot):
  1. **Dashboard**: Circular hydration progress ring, interactive click-to-wave Dripsy stage, Active & Best Streak, smart hydration pace indicator, quick `+1 Glass` / `+1 Bottle` / `Undo` / `Snooze` / `Pause` / `Test` actions, 7-day bar chart, and today's timestamped log.
  2. **Schedule**: Interval, snooze, auto-snooze, daily goal, custom glass/bottle ml volumes, `QTimeEdit` quiet-hours pickers, synthesized sound preview (`droplet`, `chime`, `gentle`, `system`), and startup integration.
  3. **Mascot Studio**: Live interactive stage with state preview chips, tummy water-fill preview slider, palette swatches, accessories, scale slider, custom sprite folder picker with live per-state validation checklist, and one-click GIF export.
  4. **History & Analytics**: 7 / 14 / 30-day interactive bar charts with dashed goal line & hover tooltips, averages, completion rate, CSV export, and safe reset-today.
  5. **Diagnostics**: Paths, active UI backend, startup status, recovery notices, session event log, log file tail, one-click open folder/log, and copy-diagnostics button.
- **Hardened Reliability Layer**:
  - **Wall-clock heartbeat timer** survives sleep/hibernate without losing reminders or spamming duplicates.
  - **Midnight pause auto-expiry** so "Pause Today" resets cleanly the next morning.
  - **Active streak protection** so your multi-day streak doesn't falsely show `0` every morning before you finish today's goal.
  - **Thread-safe atomic `fsync` JSON saves** with automatic `.bak` backup recovery and hex color validation.
  - **Async custom sprite loading** preserving GIF per-frame durations and smooth anti-aliased RGBA edges (fixed alpha-multiplication bug on semi-transparent sprites).
  - **PID-aware single-instance lock** prevents duplicate tray icons and conflicting writes.
  - **Pure-Python procedural sound synthesizer** generates gentle droplet/chime/chord WAVs locally with zero external dependencies.

---

## Installation & Quick Start

### Requirements
- Python 3.10+
- Windows 10/11 recommended (also runs cross-platform on macOS/Linux with PySide6).

### Setup
```bash
git clone https://github.com/sizwinz/WaterBuddy.git
cd WaterBuddy
pip install -r requirements.txt
python main.py
```

### CLI Options
```bash
python main.py                       # Launch (auto-selects PySide6 Qt, falls back to Tkinter)
python main.py --ui tk               # Force Tkinter fallback backend
python main.py --reset-position      # Reset companion to bottom-right corner
python main.py --diagnostics         # Print JSON diagnostics summary and exit
python main.py --export-assets ./out # Export all 8 Dripsy 2.0 animated GIFs + showcase sheet
python main.py --version             # Show version
```

### Running Silently on Windows
```bash
pythonw main.py
```

---

## User Data Locations

- **Windows**: `%APPDATA%/WaterBuddy/` (`config.json`, `stats.json`, `drink_events.json`), `%LOCALAPPDATA%/WaterBuddy/logs/waterbuddy.log`
- **macOS**: `~/Library/Application Support/WaterBuddy/`, `~/Library/Caches/WaterBuddy/logs/waterbuddy.log`
- **Linux**: `$XDG_CONFIG_HOME/WaterBuddy/` (`~/.config/WaterBuddy/`), `$XDG_STATE_HOME/WaterBuddy/logs/waterbuddy.log`

Legacy root-level `config.json` and `stats.json` files are migrated automatically on first launch and left untouched.

---

## Custom AI Sprites Support

Prefer your own animated mascot GIFs? Place them inside `assets/custom/{in,out,idle,happy,sleepy,reminder}/` (see [`assets/custom/AI_PROMPTS_GUIDE.md`](assets/custom/AI_PROMPTS_GUIDE.md)), then select **Custom AI Sprites / GIFs** inside **Mascot Studio**. Missing or unreadable states automatically show up in the validation checklist and fall back seamlessly to Dripsy 2.0.

---

## Project Architecture

```text
WaterBuddy/
├── main.py                         # CLI launcher & asset exporter
├── requirements.txt                # Pillow, pystray, PySide6
├── config.example.json             # Complete v2.0 configuration schema
├── water_buddy/
│   ├── __init__.py                 # Package version (2.0.0)
│   ├── main.py                     # Unified Qt-first / Tk-fallback orchestrator
│   ├── graphics/
│   │   ├── character.py            # Dripsy 2.0 procedural rig, tray icon & GIF exporter
│   │   └── sprite_loader.py        # Async custom sprite loader & validation reports
│   ├── ui/
│   │   ├── theme.py                # Dark & Light QSS design system
│   │   ├── widgets.py              # DripsyStage, HydrationRing, HistoryBarChart, Swatches
│   │   ├── qt_overlay.py           # True-RGBA PySide6 overlay & glassmorphic reminder popup
│   │   ├── control_center.py       # 5-tab Control Center v2.0
│   │   ├── overlay.py              # Upgraded Tkinter fallback overlay
│   │   └── settings.py             # Upgraded Tkinter fallback settings dialog
│   └── services/
│       ├── paths.py                # Cross-platform & frozen app-data paths
│       ├── storage.py              # Thread-safe atomic fsync JsonStore + .bak recovery
│       ├── config.py               # Schema defaults, validation & migration
│       ├── data.py                 # Daily counts, event log, undo, streaks, CSV export
│       ├── reminders.py            # Scheduling, quiet hours, pause expiry, pace & copy
│       ├── sound.py                # Pure-Python droplet/chime/gentle WAV synthesizer
│       ├── single_instance.py      # PID-aware single-instance lock
│       ├── startup.py              # Windows Run registry enable/disable/inspect
│       └── diagnostics.py          # Structured logging, event ring buffer & system summary
└── tests/                          # Unit tests (isolated temp directories)
```

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

All tests use temporary directories and never mutate your real Water Buddy configuration or stats.

---

## License

This project is licensed under the MIT License — see [`LICENSE`](LICENSE) for details.
