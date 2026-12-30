# Water Buddy v2.1.0

A redesigned, robust desktop hydration companion starring **Dripsy 2.0**: a custom procedural animated mascot with true 32-bit transparency, squash-and-stretch physics, live internal water fill, swappable accessories, and a modern 5-tab PySide6 Control Center.

<p align="center">
  <img src="assets/screenshots/dripsy_2_showcase.png" width="760" alt="Dripsy 2.0 Animation and Accessory Showcase" />
</p>

---

## Screenshots & Live Demo

### Floating Reminder Overlay (Light Demo & Dark Theme)
<table>
  <tr>
    <td align="center" width="46%">
      <img src="assets/screenshots/dripsy_demo.gif" width="320" alt="Live Demo: Dripsy 2.0 Reminder Popup and Drinking Animation" /><br />
      <sub><strong>Live Demo</strong>: slide-in reminder, click <code>+1 Glass</code>, drink &amp; celebrate</sub>
    </td>
    <td align="center" width="54%">
      <img src="assets/screenshots/reminder_popup.png" width="100%" alt="Floating Reminder Popup in Dark Theme" /><br />
      <sub><strong>Dark Theme</strong>: true 32-bit RGBA translucent overlay with soft drop shadow</sub>
    </td>
  </tr>
</table>

### Control Center (Dark & Light Modes)
<table>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/dashboard.png" width="100%" alt="Dashboard (Dark Mode)" /><br />
      <sub><strong>Dashboard (Dark)</strong>: progress ring, streaks, pace, quick actions &amp; log</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/dashboard_light.png" width="100%" alt="Dashboard (Light Mode)" /><br />
      <sub><strong>Dashboard (Light)</strong>: matching light theme with custom headphone accessory</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/mascot_studio.png" width="100%" alt="Mascot Studio (Dark Mode)" /><br />
      <sub><strong>Mascot Studio (Dark)</strong>: state preview chips, tummy fill &amp; palettes</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/mascot_studio_light.png" width="100%" alt="Mascot Studio (Light Mode)" /><br />
      <sub><strong>Mascot Studio (Light)</strong>: live accessory &amp; scale customization</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/schedule.png" width="100%" alt="Schedule and Reminders (Dark Mode)" /><br />
      <sub><strong>Schedule &amp; Reminders (Dark)</strong>: cadence, goals, quiet hours &amp; sounds</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/schedule_light.png" width="100%" alt="Schedule and Reminders (Light Mode)" /><br />
      <sub><strong>Schedule &amp; Reminders (Light)</strong>: sound picker &amp; startup integration</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="assets/screenshots/history.png" width="100%" alt="History and Analytics (Dark Mode)" /><br />
      <sub><strong>History &amp; Analytics (Dark)</strong>: 14-day trend, goal line &amp; CSV export</sub>
    </td>
    <td align="center" width="50%">
      <img src="assets/screenshots/history_light.png" width="100%" alt="History and Analytics (Light Mode)" /><br />
      <sub><strong>History &amp; Analytics (Light)</strong>: 7 / 14 / 30-day trend view</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="assets/screenshots/diagnostics.png" width="760" alt="System Diagnostics" /><br />
  <sub><strong>System Diagnostics</strong>: data paths, startup status, active runtime backend &amp; live log tail</sub>
</p>

---

## What's New in v2.1.0

- **Neutral Dark & Light UI Redesign**:
  - Replaced heavy navy-slate dark (`#0B1020`/`#162036`) and icy light (`#F2F6FB`) surfaces with true-neutral near-black (`#0C0C0D`/`#141416`) and neutral paper light (`#F6F6F7`/`#FFFFFF`), zero gradients, and auto contrast-adjusted dynamic mascot accents.
  - Switched to offline system font resolution (`Segoe UI Variable Text` / `Inter` / `Aptos` / `Segoe UI`, and `Cascadia Mono` / `Consolas` strictly for paths, sprite keys, and logs) with OpenType tabular figures.
  - Replaced blocky unchecked checkboxes with animated `ToggleSwitch` controls, added DPI-independent vector chevrons to `QSpinBox`, `QTimeEdit`, and `QComboBox`, replaced floating oval chips with `SegmentedControl` tracks, and added `NavButton` outline vector icons.
  - Refined `Overview` with a compact single-primary Quick Actions bar, thin `9px` flat progress ring, clean hairline drink log rows, flat square-cornered `HistoryBarChartWidget` with integer Y ticks and dashed goal line, theme-aware `ColorSwatchButton` selection rings, and semantic `StatusPill` badges for pace, startup status, and custom sprite checks.
  - Aligned `QtReminderPopup`, Tkinter `ReminderPopup`, and legacy `SettingsWindow` with the new neutral design system (documented in [`DESIGN.md`](DESIGN.md)).
- **Hardening & Fixes**:
  - Escaped untrusted event and log text in `Diagnostics` (`QTextBrowser`) before rendering.
  - Added strict string-boolean parsing (`_parse_bool`) in `ConfigStore`.
  - Normalized log handler deduplication paths on Windows in `Diagnostics`.
  - Replaced direct `quit_app()` inside signal handlers with a `_shutdown_requested` flag checked in the heartbeat loop.
  - Fixed `pystray` fallback left-click activation by setting `default=True` on the `Settings` `MenuItem` instead of the ignored `action=` keyword.

## What's New in v2.0.1

- **Control Center UI Polish**:
  - Fixed sidebar navigation height so all 5 tabs (`Dashboard`, `Schedule`, `Mascot Studio`, `History`, `Diagnostics`) remain visible without clipping or internal scrollbars.
  - Improved `Today's Log` column balance and entry spacing on the Dashboard.
  - Cleaned up `QSpinBox` and `QTimeEdit` button styling for consistent dark-theme input surfaces.
- **Documentation & Test Maintenance**:
  - Replaced legacy v1 screenshots with fresh v2.0.1 captures across all Control Center tabs and the floating reminder overlay.
  - Updated the `ControlCenterWindow` unit test mock so the full 38-test suite passes.
  - Added standalone Windows executable packaging (`WaterBuddy-v2.0.1-win64.exe`).

## Highlights from v2.0

- **All-New Original Character Rig (`Dripsy 2.0`)**:
  - Smooth cubic-Bezier mochi-droplet silhouette rendered with supersampled anti-aliasing.
  - **8 Expressive Animation States**: `idle`, `happy`, `drink`, `reminder`, `sleepy`, `in`, `out`, and `goal_reached`, complete with natural blinking, secondary tip sway, articulated stubby arms and feet, props (water glass and ringing bell), and rising particles (hearts, sparkles, droplets, Zzz, confetti).
  - **Live Internal Hydration Level**: Water gently sloshes inside Dripsy's tummy reflecting your actual daily goal progress.
  - **7 Curated Color Palettes & 6 Swappable Accessories**: Sprout Leaf, Round Glasses, Star Crown, Cozy Beanie, Headphones, or Classic Clean, plus custom hex colors.
  - **Dynamic System Tray Icon**: Crisp Dripsy icon wrapped in a live circular hydration progress ring (with status dot for pause / quiet hours).
- **Unified Pure-Qt Overlay Architecture (with Tkinter Fallback)**:
  - Runs on a **single PySide6 event loop** when installed: zero competing GUI loops and zero 100 Hz polling burn.
  - **True 32-bit RGBA translucent overlay** (`WA_TranslucentBackground`): no magenta chroma-key fringes, crisp soft shadows, and smooth cubic ease-out slide-in / slide-out.
  - Modern floating reminder speech bubble with custom vector icon (zero emoji tofu boxes), single-instance guard, smart monitor-edge clamping, and auto-snooze countdown bar.
  - Graceful fallback to the upgraded Tkinter backend when PySide6 is not installed (or with `--ui tk`).
- **Redesigned 5-Tab Control Center** (Dark & Light modes, dynamic accent matching your mascot):
  1. **Dashboard**: Circular hydration progress ring, interactive click-to-wave Dripsy stage, Active & Best Streak, smart hydration pace indicator, quick `+1 Glass` / `+1 Bottle` / `Undo` / `Snooze` / `Pause` / `Test` actions, 7-day bar chart, and today's timestamped log.
  2. **Schedule**: Interval, snooze, auto-snooze, daily goal, custom glass/bottle ml volumes, `QTimeEdit` quiet-hours pickers, synthesized sound preview (`droplet`, `chime`, `gentle`, `system`), and startup integration.
  3. **Mascot Studio**: Live interactive stage with state preview chips, tummy water-fill preview slider, palette swatches, accessories, scale slider, custom sprite folder picker with live per-state validation checklist, and one-click GIF export.
  4. **History & Analytics**: 7 / 14 / 30-day interactive bar charts with dashed goal line and hover tooltips, averages, completion rate, CSV export, and safe reset-today.
  5. **Diagnostics**: Paths, active UI backend, startup status, recovery notices, session event log, log file tail, one-click open folder/log, and copy-diagnostics button.
- **Hardened Reliability Layer**:
  - **Wall-clock heartbeat timer** survives sleep/hibernate without losing reminders or spamming duplicates.
  - **Midnight pause auto-expiry** so "Pause Today" resets cleanly the next morning.
  - **Active streak protection** so your multi-day streak does not falsely show `0` every morning before you finish today's goal.
  - **Thread-safe atomic `fsync` JSON saves** with automatic `.bak` backup recovery and hex color validation.
  - **Async custom sprite loading** preserving GIF per-frame durations and smooth anti-aliased RGBA edges (fixed alpha-multiplication bug on semi-transparent sprites).
  - **PID-aware single-instance lock** prevents duplicate tray icons and conflicting writes.
  - **Pure-Python procedural sound synthesizer** generates gentle droplet/chime/chord WAVs locally with zero external dependencies.

---

## Installation & Quick Start

### Standalone Windows Executable
Download `WaterBuddy-v2.1.0-win64.exe` from the [GitHub Releases](https://github.com/sizwinz/WaterBuddy/releases) page and launch it directly (no Python installation required).

### Run from Source

#### Requirements
- Python 3.10+
- Windows 10/11 recommended (also runs cross-platform on macOS/Linux with PySide6).

#### Setup
```bash
git clone https://github.com/sizwinz/WaterBuddy.git
cd WaterBuddy
pip install -r requirements.txt
python main.py
```

#### CLI Options
```bash
python main.py                       # Launch (auto-selects PySide6 Qt, falls back to Tkinter)
python main.py --ui tk               # Force Tkinter fallback backend
python main.py --reset-position      # Reset companion to bottom-right corner
python main.py --diagnostics         # Print JSON diagnostics summary and exit
python main.py --export-assets ./out # Export all 8 Dripsy 2.0 animated GIFs + showcase sheet
python main.py --version             # Show version
```

#### Running Silently on Windows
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
├── DESIGN.md                       # v2.1 neutral dark/light design tokens & specs
├── water_buddy/
│   ├── __init__.py                 # Package version (2.1.0)
│   ├── main.py                     # Unified Qt-first / Tk-fallback orchestrator
│   ├── graphics/
│   │   ├── character.py            # Dripsy 2.0 procedural rig, tray icon & GIF exporter
│   │   └── sprite_loader.py        # Async custom sprite loader & validation reports
│   ├── ui/
│   │   ├── theme.py                # Dark & Light QSS design system
│   │   ├── widgets.py              # DripsyStage, HydrationRing, HistoryBarChart, Swatches
│   │   ├── qt_overlay.py           # True-RGBA PySide6 overlay & floating reminder popup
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

This project is licensed under the MIT License; see [`LICENSE`](LICENSE) for details.
