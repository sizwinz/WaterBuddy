# WaterBuddy Robustness and Modern UI Design

Date: 2026-07-07
Status: Draft for review

## Goal

Evolve WaterBuddy from a working Tkinter desktop companion into a reliable daily-use Windows app with a more expressive mascot experience and a modern control center.

The first implementation track should use a hybrid architecture:

- Keep the existing Tkinter floating companion overlay for now.
- Add a PySide/Qt control center for dashboard, settings, companion customization, diagnostics, and future stats views.
- Harden persistence, reminders, startup behavior, logging, and tests underneath both UIs.

This avoids rewriting the most specialized behavior first while still giving the app a visible quality jump.

## Current Project Shape

The current app has a compact structure:

- `main.py` starts `WaterBuddyApp`.
- `water_buddy/main.py` coordinates config, tray, reminder scheduling, startup, and app lifecycle.
- `water_buddy/ui/overlay.py` owns the draggable transparent mascot window and reminder popup.
- `water_buddy/ui/settings.py` owns the current Tkinter settings window.
- `water_buddy/services/config.py` and `water_buddy/services/data.py` read and write JSON files in the project root.
- `water_buddy/services/startup.py` manages Windows Run registry integration.
- `water_buddy/graphics/character.py` and `water_buddy/graphics/sprite_loader.py` produce procedural and custom animation frames.

The main issues to address are user data stored in the repo root, real state mutation in tests, silent failures, limited validation, synchronous custom GIF loading, and a settings UI that does not match the personality or ambition of the app.

## Product Direction

WaterBuddy should feel like a cute desktop companion with a serious reliability layer.

The mascot remains the emotional center:

- Reminds the user to hydrate.
- Reacts to drink, snooze, reminder, idle, and sleep states.
- Supports custom sprites and procedural fallback.
- Can be tested from settings without waiting for the reminder timer.

The new control center becomes the practical center:

- Shows today progress, daily goal, streak, next reminder, and pause state.
- Edits reminder, quiet hours, sound, startup, and overlay settings.
- Manages companion customization and sprite folders.
- Shows diagnostics such as data location, log file, startup status, and recent recoverable errors.

## Architecture

### Core Services

Create service boundaries that can be used by both Tkinter and Qt:

- `AppPaths`: resolves config, stats, logs, cache, and asset paths.
- `ConfigStore`: loads, validates, saves, backs up, and recovers config.
- `StatsStore`: logs drinks, reads history, calculates streaks, and supports test-injected storage paths.
- `ReminderScheduler`: owns interval, snooze, quiet-hours, pause-today, and next-reminder calculations.
- `StartupService`: enables, disables, checks, and reports startup registration status.
- `AppLogger`: writes structured app logs and surfaces recent warnings/errors for diagnostics.

The existing `WaterBuddyApp` should shrink into orchestration code that wires services to tray, overlay, and control center.

### Tkinter Overlay

Keep `CharacterOverlay` during the first phase, but isolate it behind a small interface:

- `show_reminder(on_ready)`
- `celebrate_drink()`
- `show_sleepy()`
- `hide_or_settle()`
- `reload_character(config)`
- `destroy()`

This keeps transparent window behavior stable while allowing later replacement with Qt if desired.

### Qt Control Center

Add a new PySide/Qt window for the main app UI. It should not duplicate scheduling logic or persistence logic. It should read and write through services.

Initial sections:

- Dashboard
- Reminder settings
- Companion customization
- Diagnostics

The old Tkinter settings window can remain temporarily behind a fallback flag during transition, but the intended user-facing settings surface becomes Qt.

## Data and Persistence

Move user-writable data out of the repository root.

Recommended default on Windows:

- Config: `%APPDATA%/WaterBuddy/config.json`
- Stats: `%APPDATA%/WaterBuddy/stats.json`
- Logs: `%LOCALAPPDATA%/WaterBuddy/logs/waterbuddy.log`
- Cache: `%LOCALAPPDATA%/WaterBuddy/cache/`

During migration:

1. If app-data files exist, use them.
2. If root `config.json` or `stats.json` exists and app-data files do not, copy them into app data.
3. Leave root files untouched.
4. Log the migration result.

Config saving should write to a temporary file first, then atomically replace the target where possible. Before overwriting a valid existing file, keep a `.bak` copy.

Config loading should:

- Merge known defaults.
- Ignore unknown keys but preserve them when feasible.
- Validate types and ranges.
- Recover from corrupt JSON by loading the backup or defaults.
- Report recovery in diagnostics.

Stats saving should use the same safe-write pattern.

## Reminder Behavior

Reminder behavior should be testable without Tkinter timers.

Extract pure scheduling decisions:

- Next reminder after normal drink.
- Next reminder after snooze.
- Quiet-hours suppression.
- Pause-today suppression.
- Manual test reminder ignores quiet hours.

The UI timer layer should only schedule callbacks based on decisions from `ReminderScheduler`.

The tray title and dashboard should both read from the same reminder state so countdowns do not drift.

## UI Design

### Dashboard

The dashboard should be compact and useful:

- Current progress as `today_count / daily_goal`.
- Streak.
- Next reminder countdown.
- Pause/resume today.
- Quick actions: `+1 Glass`, `+1 Bottle`, `Snooze`, `Test Reminder`.

The design should feel playful but not crowded. Avoid a marketing-style page. This is a daily utility, so the layout should be scannable and fast.

### Reminder Settings

Controls:

- Reminder interval.
- Snooze length.
- Daily goal.
- Quiet hours enabled.
- Quiet-hours start and end.
- Sound enabled.
- Start with Windows.

Validation should happen before save, with clear inline error messages.

### Companion Customization

Controls:

- Default procedural mascot color.
- Character source: default or custom sprites.
- Custom sprite folder picker.
- Sprite state availability checklist: `in`, `out`, `idle`, `happy`, `sleepy`, `reminder`.
- Preview/test reminder.

If custom sprites are missing or invalid, the UI should explain which states will fall back to default frames.

### Diagnostics

Show:

- Config path.
- Stats path.
- Log path.
- Startup status.
- Last config recovery event, if any.
- Recent warnings from sprite loading or startup registration.

This is not a developer console. It should help a normal user understand why something did not work.

## Companion Personality

Improve personality without making the app noisy:

- Make idle, happy, sleepy, and reminder states visually distinct.
- Let snooze in desktop-pet mode keep the mascot sleepy until the next reminder.
- Keep quick actions available from tray and overlay context menu.
- Add copy that feels friendly but short.

The UI should not over-explain itself. Labels should be clear, and diagnostics should only appear when needed.

## Error Handling

Replace silent failures with logged, user-visible diagnostics where appropriate.

Examples:

- Startup registry write fails: log it and show startup status as failed.
- Config JSON is corrupt: restore backup/defaults, log recovery, and show diagnostics.
- Sprite folder is invalid: keep defaults, show missing/invalid states in control center.
- GIF/frame loading fails: skip the bad file, log it, and keep the app running.

Crashes during normal reminder operation should be avoided. Recoverable errors should degrade to defaults.

## Testing

Tests must stop mutating real `config.json` and `stats.json`.

Add test coverage for:

- App path resolution with injected base directories.
- Config migration from repo root to app data.
- Config validation and corrupt-file recovery.
- Atomic save and backup behavior.
- Stats logging, history, and streaks using temp files.
- Reminder scheduling decisions.
- Startup command construction without touching the real registry.
- Sprite loading fallback behavior.

UI smoke tests can be limited at first. The priority is service-level confidence and no real user-data writes during tests.

## Implementation Phases

### Phase 1: Robust Core

- Introduce app paths and injectable storage paths.
- Move config and stats to app data with migration.
- Add safe save, backups, and recovery.
- Add logging.
- Isolate tests from real data.

### Phase 2: Scheduling and Startup Hardening

- Extract reminder scheduling decisions.
- Make tray/dashboard countdown state shared.
- Add startup status checking and error reporting.
- Add focused tests for scheduling and startup.

### Phase 3: Qt Control Center

- Add PySide dependency.
- Build dashboard, settings, customization, and diagnostics screens.
- Wire all screens through services.
- Keep the existing Tkinter overlay.

### Phase 4: Companion Polish

- Improve state transitions and preview behavior.
- Add sprite validation and clearer fallback reporting.
- Polish popup copy and actions.
- Reduce synchronous loading stalls where practical.

### Phase 5: Packaging Readiness

- Prepare PyInstaller or equivalent packaging.
- Ensure app-data paths work in packaged mode.
- Include assets correctly.
- Document installation, startup behavior, data locations, and troubleshooting.

## Non-Goals for the First Pass

- Rewriting the mascot overlay in Qt.
- Adding cloud sync or accounts.
- Adding telemetry.
- Building a full analytics dashboard.
- Replacing JSON storage with a database.

## Success Criteria

- Running tests does not mutate real user config or stats.
- App data is stored outside the repository root.
- Corrupt config/stat files recover without crashing.
- Startup failures are visible in diagnostics.
- Reminder scheduling can be tested without running the GUI loop.
- The user has a modern control center for everyday settings and customization.
- The mascot remains functional and expressive throughout the transition.
