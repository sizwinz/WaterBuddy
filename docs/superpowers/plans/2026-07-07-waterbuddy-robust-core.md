# WaterBuddy Robust Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make WaterBuddy safe for daily use by moving user data out of the repo, adding recoverable persistence, isolating tests, logging diagnostics, and extracting reminder scheduling from GUI timers.

**Architecture:** Add focused service modules under `water_buddy/services/` and keep the current Tkinter overlay intact. Preserve existing public function names such as `cfgmod.load_config()` and `datamod.log_drink()` through compatibility wrappers so UI changes can be incremental.

**Tech Stack:** Python standard library, Tkinter, Pillow, pystray, `unittest`, JSON storage, Windows user app-data paths.

---

## Scope Check

This plan implements the robust core and scheduling/startup hardening from the approved design. It does not implement the PySide/Qt control center; that should be a separate plan after these services are stable and tested.

## Planned File Structure

- Create `water_buddy/services/paths.py`: resolve repo root, user config path, user stats path, log path, cache path, and optional test overrides.
- Create `water_buddy/services/storage.py`: safe JSON loading, backup recovery, atomic save, migration copy helper.
- Modify `water_buddy/services/config.py`: expose `ConfigStore`, validation, migration from root `config.json`, and existing `load_config`/`save_config` wrappers.
- Modify `water_buddy/services/data.py`: expose `StatsStore`, migration from root `stats.json`, safe writes, and existing stats wrappers.
- Create `water_buddy/services/diagnostics.py`: configure app logging and keep recent warnings for UI diagnostics.
- Modify `water_buddy/services/startup.py`: return structured startup status instead of swallowing failures.
- Create `water_buddy/services/reminders.py`: pure reminder scheduling and label formatting.
- Modify `water_buddy/main.py`: wire stores, logger, startup status, and reminder scheduler while preserving current UI behavior.
- Modify `water_buddy/ui/settings.py`: save through the config wrapper; no Qt work in this plan.
- Replace `tests/test_waterbuddy.py` with focused non-mutating tests.
- Create `tests/test_paths_storage.py`, `tests/test_config_store.py`, `tests/test_stats_store.py`, `tests/test_reminders.py`, and `tests/test_startup.py`.
- Update `README.md`: document app-data locations and safe test behavior.

---

### Task 1: App Paths and Safe JSON Storage

**Files:**
- Create: `water_buddy/services/paths.py`
- Create: `water_buddy/services/storage.py`
- Create: `tests/test_paths_storage.py`

- [ ] **Step 1: Write failing tests for path resolution and safe storage**

Create `tests/test_paths_storage.py`:

```python
import json
import os
import tempfile
import unittest
from pathlib import Path

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


class TestAppPathsAndStorage(unittest.TestCase):
    def test_app_paths_uses_injected_base_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local")

            self.assertEqual(paths.config_path, Path(tmp) / "roaming" / "WaterBuddy" / "config.json")
            self.assertEqual(paths.stats_path, Path(tmp) / "roaming" / "WaterBuddy" / "stats.json")
            self.assertEqual(paths.log_path, Path(tmp) / "local" / "WaterBuddy" / "logs" / "waterbuddy.log")
            self.assertEqual(paths.cache_dir, Path(tmp) / "local" / "WaterBuddy" / "cache")

    def test_json_store_recovers_from_backup_when_primary_is_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            backup = Path(tmp) / "config.json.bak"
            path.write_text("{bad json", encoding="utf-8")
            backup.write_text(json.dumps({"interval_minutes": 30}), encoding="utf-8")

            store = JsonStore(path)
            result = store.load(default={"interval_minutes": 45})

            self.assertEqual(result.data["interval_minutes"], 30)
            self.assertEqual(result.source, "backup")
            self.assertTrue(result.recovered)

    def test_json_store_safe_save_writes_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stats.json"
            path.write_text(json.dumps({"2026-07-06": 8}), encoding="utf-8")

            store = JsonStore(path)
            store.save({"2026-07-07": 2})

            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"2026-07-07": 2})
            self.assertEqual(json.loads(Path(f"{path}.bak").read_text(encoding="utf-8")), {"2026-07-06": 8})

    def test_copy_if_missing_leaves_source_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "root_stats.json"
            target = Path(tmp) / "appdata" / "stats.json"
            source.write_text(json.dumps({"2026-07-07": 5}), encoding="utf-8")

            copied = copy_if_missing(source, target)

            self.assertTrue(copied)
            self.assertEqual(json.loads(source.read_text(encoding="utf-8")), {"2026-07-07": 5})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"2026-07-07": 5})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
python -m unittest tests.test_paths_storage -v
```

Expected: FAIL with `ModuleNotFoundError` for `water_buddy.services.paths` or `water_buddy.services.storage`.

- [ ] **Step 3: Implement `AppPaths`**

Create `water_buddy/services/paths.py`:

```python
"""Filesystem paths for Water Buddy user data and bundled assets."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


APP_DIR_NAME = "WaterBuddy"


@dataclass(frozen=True)
class AppPaths:
    repo_root: Path
    config_dir: Path
    local_dir: Path

    @classmethod
    def default(cls) -> "AppPaths":
        repo_root = Path(__file__).resolve().parents[2]
        roaming_base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        local_base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return cls.from_base_dirs(roaming_base, local_base, repo_root=repo_root)

    @classmethod
    def from_base_dirs(cls, roaming_base: Path, local_base: Path, repo_root: Path | None = None) -> "AppPaths":
        resolved_repo_root = repo_root or Path(__file__).resolve().parents[2]
        return cls(
            repo_root=Path(resolved_repo_root),
            config_dir=Path(roaming_base) / APP_DIR_NAME,
            local_dir=Path(local_base) / APP_DIR_NAME,
        )

    @property
    def config_path(self) -> Path:
        return self.config_dir / "config.json"

    @property
    def stats_path(self) -> Path:
        return self.config_dir / "stats.json"

    @property
    def log_path(self) -> Path:
        return self.local_dir / "logs" / "waterbuddy.log"

    @property
    def cache_dir(self) -> Path:
        return self.local_dir / "cache"

    @property
    def legacy_config_path(self) -> Path:
        return self.repo_root / "config.json"

    @property
    def legacy_stats_path(self) -> Path:
        return self.repo_root / "stats.json"

    @property
    def root_main_path(self) -> Path:
        return self.repo_root / "main.py"

    def ensure_dirs(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Implement safe JSON storage helpers**

Create `water_buddy/services/storage.py`:

```python
"""Safe JSON persistence helpers for Water Buddy."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class LoadResult:
    data: dict[str, Any]
    source: str
    recovered: bool = False
    error: str | None = None


class JsonStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.backup_path = Path(f"{self.path}.bak")

    def load(self, default: dict[str, Any]) -> LoadResult:
        if not self.path.exists():
            return LoadResult(dict(default), "default")
        try:
            return LoadResult(self._read_json(self.path), "primary")
        except (json.JSONDecodeError, OSError) as exc:
            if self.backup_path.exists():
                try:
                    return LoadResult(self._read_json(self.backup_path), "backup", recovered=True, error=str(exc))
                except (json.JSONDecodeError, OSError):
                    pass
            return LoadResult(dict(default), "default", recovered=True, error=str(exc))

    def save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            shutil.copy2(self.path, self.backup_path)
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
        temp_path = Path(temp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
            os.replace(temp_path, self.path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}


def copy_if_missing(source: Path, target: Path) -> bool:
    source = Path(source)
    target = Path(target)
    if not source.exists() or target.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return True
```

- [ ] **Step 5: Run tests and commit**

Run:

```bash
python -m unittest tests.test_paths_storage -v
```

Expected: `Ran 4 tests` and `OK`.

Commit:

```bash
git add water_buddy/services/paths.py water_buddy/services/storage.py tests/test_paths_storage.py
git commit -m "feat: add safe app data storage"
```

---

### Task 2: Config Store, Validation, and Migration

**Files:**
- Modify: `water_buddy/services/config.py`
- Create: `tests/test_config_store.py`

- [ ] **Step 1: Write failing config tests**

Create `tests/test_config_store.py`:

```python
import json
import tempfile
import unittest
from pathlib import Path

from water_buddy.services.config import ConfigStore, DEFAULTS
from water_buddy.services.paths import AppPaths


class TestConfigStore(unittest.TestCase):
    def make_paths(self, tmp):
        return AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local", repo_root=Path(tmp) / "repo")

    def test_load_migrates_legacy_config_without_deleting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            paths.repo_root.mkdir(parents=True)
            paths.legacy_config_path.write_text(json.dumps({"interval_minutes": 20}), encoding="utf-8")

            store = ConfigStore(paths)
            cfg = store.load()

            self.assertEqual(cfg["interval_minutes"], 20)
            self.assertTrue(paths.legacy_config_path.exists())
            self.assertTrue(paths.config_path.exists())

    def test_load_merges_defaults_and_clamps_bad_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            paths.config_path.parent.mkdir(parents=True)
            paths.config_path.write_text(json.dumps({
                "interval_minutes": -5,
                "snooze_minutes": "bad",
                "daily_goal_glasses": 0,
                "quiet_hours_start": "99:99",
                "overlay_mode": "unknown",
                "custom_sprites_path": "assets/custom"
            }), encoding="utf-8")

            cfg = ConfigStore(paths).load()

            self.assertEqual(cfg["interval_minutes"], DEFAULTS["interval_minutes"])
            self.assertEqual(cfg["snooze_minutes"], DEFAULTS["snooze_minutes"])
            self.assertEqual(cfg["daily_goal_glasses"], DEFAULTS["daily_goal_glasses"])
            self.assertEqual(cfg["quiet_hours_start"], DEFAULTS["quiet_hours_start"])
            self.assertEqual(cfg["overlay_mode"], "slide_in_overlay")

    def test_save_uses_appdata_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = self.make_paths(tmp)
            cfg = DEFAULTS.copy()
            cfg["interval_minutes"] = 35

            ConfigStore(paths).save(cfg)

            self.assertEqual(json.loads(paths.config_path.read_text(encoding="utf-8"))["interval_minutes"], 35)
            self.assertFalse(paths.legacy_config_path.exists())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run config tests to verify they fail**

Run:

```bash
python -m unittest tests.test_config_store -v
```

Expected: FAIL because `ConfigStore` does not exist.

- [ ] **Step 3: Replace `water_buddy/services/config.py` with store-backed config**

Use this implementation:

```python
"""Config storage for Water Buddy."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


DEFAULTS = {
    "interval_minutes": 45,
    "snooze_minutes": 10,
    "daily_goal_glasses": 8,
    "sound_enabled": True,
    "start_with_windows": True,
    "quiet_hours_enabled": True,
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "07:00",
    "character_scale": 1.0,
    "character_x": None,
    "character_y": None,
    "character_color": "#5DC2E8",
    "overlay_mode": "slide_in_overlay",
    "character_source": "default",
    "custom_sprites_path": "assets/custom",
    "slide_speed": 15,
}

CONFIG_PATH = str(AppPaths.default().config_path)
_DEFAULT_STORE: "ConfigStore | None" = None


class ConfigStore:
    def __init__(self, paths: AppPaths | None = None):
        self.paths = paths or AppPaths.default()
        self.json_store = JsonStore(self.paths.config_path)
        self.last_recovery_message: str | None = None
        self.migrated_from_legacy = False

    def load(self) -> dict[str, Any]:
        self.paths.ensure_dirs()
        self.migrated_from_legacy = copy_if_missing(self.paths.legacy_config_path, self.paths.config_path)
        result = self.json_store.load(DEFAULTS)
        cfg = self.validate(result.data)
        if result.recovered:
            self.last_recovery_message = f"Recovered config from {result.source} at {datetime.now().isoformat(timespec='seconds')}"
            self.json_store.save(cfg)
        elif result.source == "default" and not self.paths.config_path.exists():
            self.json_store.save(cfg)
        return cfg

    def save(self, cfg: dict[str, Any]) -> dict[str, Any]:
        clean = self.validate(cfg)
        self.paths.ensure_dirs()
        self.json_store.save(clean)
        return clean

    def validate(self, raw: dict[str, Any]) -> dict[str, Any]:
        cfg = DEFAULTS.copy()
        cfg.update(raw if isinstance(raw, dict) else {})
        cfg["interval_minutes"] = _bounded_int(cfg.get("interval_minutes"), DEFAULTS["interval_minutes"], 1, 240)
        cfg["snooze_minutes"] = _bounded_int(cfg.get("snooze_minutes"), DEFAULTS["snooze_minutes"], 1, 60)
        cfg["daily_goal_glasses"] = _bounded_int(cfg.get("daily_goal_glasses"), DEFAULTS["daily_goal_glasses"], 1, 50)
        cfg["slide_speed"] = _bounded_int(cfg.get("slide_speed"), DEFAULTS["slide_speed"], 5, 60)
        cfg["character_scale"] = _bounded_float(cfg.get("character_scale"), DEFAULTS["character_scale"], 0.5, 3.0)
        cfg["sound_enabled"] = bool(cfg.get("sound_enabled"))
        cfg["start_with_windows"] = bool(cfg.get("start_with_windows"))
        cfg["quiet_hours_enabled"] = bool(cfg.get("quiet_hours_enabled"))
        cfg["quiet_hours_start"] = _time_or_default(cfg.get("quiet_hours_start"), DEFAULTS["quiet_hours_start"])
        cfg["quiet_hours_end"] = _time_or_default(cfg.get("quiet_hours_end"), DEFAULTS["quiet_hours_end"])
        cfg["overlay_mode"] = cfg.get("overlay_mode") if cfg.get("overlay_mode") in {"slide_in_overlay", "desktop_pet"} else DEFAULTS["overlay_mode"]
        cfg["character_source"] = cfg.get("character_source") if cfg.get("character_source") in {"default", "custom"} else DEFAULTS["character_source"]
        cfg["custom_sprites_path"] = str(cfg.get("custom_sprites_path") or DEFAULTS["custom_sprites_path"])
        cfg["character_color"] = str(cfg.get("character_color") or DEFAULTS["character_color"])
        cfg["character_x"] = _optional_int(cfg.get("character_x"))
        cfg["character_y"] = _optional_int(cfg.get("character_y"))
        return cfg


def _bounded_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if minimum <= parsed <= maximum else default


def _bounded_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if minimum <= parsed <= maximum else default


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _time_or_default(value: Any, default: str) -> str:
    text = str(value)
    try:
        datetime.strptime(text, "%H:%M")
    except ValueError:
        return default
    return text


def get_default_store() -> ConfigStore:
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = ConfigStore()
    return _DEFAULT_STORE


def set_default_store(store: ConfigStore | None) -> None:
    global _DEFAULT_STORE
    _DEFAULT_STORE = store


def load_config() -> dict[str, Any]:
    return get_default_store().load()


def save_config(cfg: dict[str, Any]) -> None:
    get_default_store().save(cfg)
```

- [ ] **Step 4: Run tests and commit**

Run:

```bash
python -m unittest tests.test_config_store tests.test_paths_storage -v
```

Expected: all tests pass.

Commit:

```bash
git add water_buddy/services/config.py tests/test_config_store.py
git commit -m "feat: harden config storage"
```

---

### Task 3: Stats Store and Non-Mutating Tests

**Files:**
- Modify: `water_buddy/services/data.py`
- Replace: `tests/test_waterbuddy.py`
- Create: `tests/test_stats_store.py`

- [ ] **Step 1: Write failing stats tests**

Create `tests/test_stats_store.py`:

```python
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from water_buddy.services.data import StatsStore
from water_buddy.services.paths import AppPaths


class TestStatsStore(unittest.TestCase):
    def make_store(self, tmp):
        paths = AppPaths.from_base_dirs(Path(tmp) / "roaming", Path(tmp) / "local", repo_root=Path(tmp) / "repo")
        return StatsStore(paths), paths

    def test_log_drink_uses_appdata_stats_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)

            count = store.log_drink(2)

            self.assertEqual(count, 2)
            self.assertEqual(json.loads(paths.stats_path.read_text(encoding="utf-8"))[date.today().isoformat()], 2)
            self.assertFalse(paths.legacy_stats_path.exists())

    def test_load_migrates_legacy_stats_without_deleting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.repo_root.mkdir(parents=True)
            paths.legacy_stats_path.write_text(json.dumps({date.today().isoformat(): 4}), encoding="utf-8")

            self.assertEqual(store.get_today_count(), 4)
            self.assertTrue(paths.legacy_stats_path.exists())
            self.assertTrue(paths.stats_path.exists())

    def test_get_history_returns_oldest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.stats_path.parent.mkdir(parents=True)
            today = date.today()
            paths.stats_path.write_text(json.dumps({
                today.isoformat(): 3,
                (today - timedelta(days=1)).isoformat(): 2
            }), encoding="utf-8")

            history = store.get_history(days=2)

            self.assertEqual(history, [
                ((today - timedelta(days=1)).isoformat(), 2),
                (today.isoformat(), 3),
            ])

    def test_get_streak_counts_consecutive_goal_days(self):
        with tempfile.TemporaryDirectory() as tmp:
            store, paths = self.make_store(tmp)
            paths.stats_path.parent.mkdir(parents=True)
            today = date.today()
            paths.stats_path.write_text(json.dumps({
                today.isoformat(): 8,
                (today - timedelta(days=1)).isoformat(): 8,
                (today - timedelta(days=2)).isoformat(): 4
            }), encoding="utf-8")

            self.assertEqual(store.get_streak(8), 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Replace the mutating legacy test**

Replace `tests/test_waterbuddy.py` with sprite-only tests:

```python
import os
import sys
import tempfile
import unittest

from PIL import Image

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from water_buddy.graphics.sprite_loader import load_animation_frames


class TestWaterBuddySprites(unittest.TestCase):
    def test_default_sprite_loading(self):
        cfg = {"character_source": "default", "character_color": "#5DC2E8"}
        frames = load_animation_frames(cfg, size=100)
        for state in ["in", "out", "idle", "happy", "sleepy", "reminder"]:
            self.assertIn(state, frames)
            self.assertGreater(len(frames[state]), 0)
            self.assertEqual(frames[state][0].size, (100, 100))
            self.assertEqual(frames[state][0].mode, "RGBA")

    def test_custom_sprite_loading_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            in_dir = os.path.join(tmpdir, "in")
            os.makedirs(in_dir)
            Image.new("RGBA", (50, 50), (255, 0, 0, 255)).save(os.path.join(in_dir, "01.png"))
            Image.new("RGBA", (50, 50), (0, 255, 0, 255)).save(os.path.join(in_dir, "02.png"))

            cfg = {"character_source": "custom", "custom_sprites_path": tmpdir}
            frames = load_animation_frames(cfg, size=140)

            self.assertEqual(len(frames["in"]), 2)
            self.assertEqual(frames["in"][0].size, (140, 140))
            self.assertEqual(len(frames["out"]), 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: Run tests to verify they fail**

Run:

```bash
python -m unittest tests.test_stats_store tests.test_waterbuddy -v
```

Expected: FAIL because `StatsStore` does not exist; sprite tests should pass.

- [ ] **Step 4: Replace `water_buddy/services/data.py` with store-backed stats**

Use this implementation:

```python
"""Tracks daily drink counts, streaks, and history."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


DATA_PATH = str(AppPaths.default().stats_path)
_DEFAULT_STORE: "StatsStore | None" = None


class StatsStore:
    def __init__(self, paths: AppPaths | None = None):
        self.paths = paths or AppPaths.default()
        self.json_store = JsonStore(self.paths.stats_path)
        self.migrated_from_legacy = False

    def load(self) -> dict[str, int]:
        self.paths.ensure_dirs()
        self.migrated_from_legacy = copy_if_missing(self.paths.legacy_stats_path, self.paths.stats_path)
        result = self.json_store.load({})
        return self._clean(result.data)

    def save(self, data: dict[str, int]) -> None:
        self.paths.ensure_dirs()
        self.json_store.save(self._clean(data))

    def log_drink(self, amount: int = 1) -> int:
        data = self.load()
        today = date.today().isoformat()
        data[today] = data.get(today, 0) + max(1, int(amount))
        self.save(data)
        return data[today]

    def get_today_count(self) -> int:
        return self.load().get(date.today().isoformat(), 0)

    def get_streak(self, daily_goal: int) -> int:
        data = self.load()
        streak = 0
        day = date.today()
        goal = max(1, int(daily_goal))
        while True:
            key = day.isoformat()
            if data.get(key, 0) >= goal:
                streak += 1
                day -= timedelta(days=1)
            else:
                break
        return streak

    def get_history(self, days: int = 7) -> list[tuple[str, int]]:
        data = self.load()
        result = []
        day = date.today()
        for _ in range(max(1, int(days))):
            key = day.isoformat()
            result.append((key, data.get(key, 0)))
            day -= timedelta(days=1)
        return list(reversed(result))

    @staticmethod
    def _clean(raw: dict[str, Any]) -> dict[str, int]:
        clean = {}
        for key, value in (raw or {}).items():
            try:
                clean[str(key)] = max(0, int(value))
            except (TypeError, ValueError):
                continue
        return clean


def get_default_store() -> StatsStore:
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = StatsStore()
    return _DEFAULT_STORE


def set_default_store(store: StatsStore | None) -> None:
    global _DEFAULT_STORE
    _DEFAULT_STORE = store


def _load() -> dict[str, int]:
    return get_default_store().load()


def _save(data: dict[str, int]) -> None:
    get_default_store().save(data)


def log_drink(amount: int = 1) -> int:
    return get_default_store().log_drink(amount)


def get_today_count() -> int:
    return get_default_store().get_today_count()


def get_streak(daily_goal: int) -> int:
    return get_default_store().get_streak(daily_goal)


def get_history(days: int = 7) -> list[tuple[str, int]]:
    return get_default_store().get_history(days)
```

- [ ] **Step 5: Run tests and commit**

Run:

```bash
python -m unittest tests.test_stats_store tests.test_waterbuddy tests.test_config_store tests.test_paths_storage -v
```

Expected: all tests pass and no repo-root `stats.json` changes occur.

Commit:

```bash
git add water_buddy/services/data.py tests/test_stats_store.py tests/test_waterbuddy.py
git commit -m "feat: harden stats storage"
```

---

### Task 4: Diagnostics and Startup Status

**Files:**
- Create: `water_buddy/services/diagnostics.py`
- Modify: `water_buddy/services/startup.py`
- Create: `tests/test_startup.py`

- [ ] **Step 1: Write failing startup tests**

Create `tests/test_startup.py`:

```python
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from water_buddy.services.startup import StartupStatus, build_startup_command, enable_startup, disable_startup


class TestStartupService(unittest.TestCase):
    def test_build_startup_command_prefers_pythonw(self):
        with tempfile.TemporaryDirectory() as tmp:
            pythonw = Path(tmp) / "pythonw.exe"
            pythonw.write_text("", encoding="utf-8")
            with mock.patch.object(sys, "executable", str(Path(tmp) / "python.exe")):
                command = build_startup_command(str(Path(tmp) / "main.py"))

            self.assertEqual(command, f'"{pythonw}" "{Path(tmp) / "main.py"}"')

    def test_enable_startup_reports_unsupported_platform(self):
        with mock.patch.object(sys, "platform", "linux"):
            status = enable_startup("main.py")

        self.assertIsInstance(status, StartupStatus)
        self.assertFalse(status.enabled)
        self.assertEqual(status.state, "unsupported")

    def test_disable_startup_reports_unsupported_platform(self):
        with mock.patch.object(sys, "platform", "linux"):
            status = disable_startup()

        self.assertFalse(status.enabled)
        self.assertEqual(status.state, "unsupported")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run startup tests to verify they fail**

Run:

```bash
python -m unittest tests.test_startup -v
```

Expected: FAIL because `StartupStatus` and `build_startup_command` do not exist.

- [ ] **Step 3: Add diagnostics logger**

Create `water_buddy/services/diagnostics.py`:

```python
"""Logging and lightweight diagnostics for Water Buddy."""
from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from water_buddy.services.paths import AppPaths


@dataclass(frozen=True)
class DiagnosticEvent:
    level: str
    message: str


class Diagnostics:
    def __init__(self, paths: AppPaths | None = None, max_events: int = 25):
        self.paths = paths or AppPaths.default()
        self.events: deque[DiagnosticEvent] = deque(maxlen=max_events)
        self.logger = logging.getLogger("water_buddy")

    def configure_logging(self) -> logging.Logger:
        self.paths.ensure_dirs()
        self.logger.setLevel(logging.INFO)
        if not any(getattr(handler, "baseFilename", None) == str(self.paths.log_path) for handler in self.logger.handlers):
            handler = logging.FileHandler(self.paths.log_path, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            self.logger.addHandler(handler)
        return self.logger

    def info(self, message: str) -> None:
        self.configure_logging().info(message)

    def warning(self, message: str) -> None:
        self.events.append(DiagnosticEvent("warning", message))
        self.configure_logging().warning(message)

    def error(self, message: str) -> None:
        self.events.append(DiagnosticEvent("error", message))
        self.configure_logging().error(message)

    def recent_events(self) -> list[DiagnosticEvent]:
        return list(self.events)
```

- [ ] **Step 4: Replace startup service with structured status**

Replace `water_buddy/services/startup.py` with:

```python
"""Windows startup registration for Water Buddy."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass


APP_NAME = "WaterBuddy"
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass(frozen=True)
class StartupStatus:
    enabled: bool
    state: str
    message: str
    command: str | None = None


def build_startup_command(main_script_path: str) -> str:
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    return f'"{pythonw}" "{main_script_path}"'


def enable_startup(main_script_path: str) -> StartupStatus:
    if sys.platform != "win32":
        return StartupStatus(False, "unsupported", "Startup registration is only supported on Windows.")
    import winreg

    command = build_startup_command(main_script_path)
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        finally:
            winreg.CloseKey(key)
        return StartupStatus(True, "enabled", "Startup registration is enabled.", command)
    except OSError as exc:
        return StartupStatus(False, "error", f"Could not enable startup: {exc}", command)


def disable_startup() -> StartupStatus:
    if sys.platform != "win32":
        return StartupStatus(False, "unsupported", "Startup registration is only supported on Windows.")
    import winreg

    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        finally:
            winreg.CloseKey(key)
        return StartupStatus(False, "disabled", "Startup registration is disabled.")
    except OSError as exc:
        return StartupStatus(False, "error", f"Could not disable startup: {exc}")
```

- [ ] **Step 5: Run tests and commit**

Run:

```bash
python -m unittest tests.test_startup -v
```

Expected: `Ran 3 tests` and `OK`.

Commit:

```bash
git add water_buddy/services/diagnostics.py water_buddy/services/startup.py tests/test_startup.py
git commit -m "feat: report startup diagnostics"
```

---

### Task 5: Pure Reminder Scheduler

**Files:**
- Create: `water_buddy/services/reminders.py`
- Create: `tests/test_reminders.py`

- [ ] **Step 1: Write failing reminder tests**

Create `tests/test_reminders.py`:

```python
import datetime as dt
import unittest

from water_buddy.services.reminders import ReminderScheduler


class TestReminderScheduler(unittest.TestCase):
    def test_quiet_hours_same_day(self):
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "09:00",
            "quiet_hours_end": "17:00",
        })

        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 12, 0)))
        self.assertFalse(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 18, 0)))

    def test_quiet_hours_overnight(self):
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
        })

        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 23, 30)))
        self.assertTrue(scheduler.in_quiet_hours(dt.datetime(2026, 7, 8, 6, 30)))
        self.assertFalse(scheduler.in_quiet_hours(dt.datetime(2026, 7, 7, 12, 0)))

    def test_next_reminder_uses_interval_or_override(self):
        now = dt.datetime(2026, 7, 7, 10, 0)
        scheduler = ReminderScheduler({"interval_minutes": 45, "snooze_minutes": 10})

        self.assertEqual(scheduler.next_reminder_time(now), dt.datetime(2026, 7, 7, 10, 45))
        self.assertEqual(scheduler.next_reminder_time(now, minutes=10), dt.datetime(2026, 7, 7, 10, 10))

    def test_should_fire_respects_pause_and_quiet_hours(self):
        now = dt.datetime(2026, 7, 7, 23, 30)
        scheduler = ReminderScheduler({
            "quiet_hours_enabled": True,
            "quiet_hours_start": "23:00",
            "quiet_hours_end": "07:00",
        })

        self.assertFalse(scheduler.should_fire(now, paused_today=False))
        self.assertFalse(scheduler.should_fire(now, paused_today=True, ignore_quiet=True))
        self.assertTrue(scheduler.should_fire(now, paused_today=False, ignore_quiet=True))

    def test_status_label(self):
        now = dt.datetime(2026, 7, 7, 10, 0, 0)
        next_time = dt.datetime(2026, 7, 7, 10, 14, 20)
        scheduler = ReminderScheduler({"quiet_hours_enabled": False})

        self.assertEqual(
            scheduler.status_label(now, next_time, paused_today=False),
            "Next Reminder in: 14m 20s (at 10:14 AM)",
        )


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run reminder tests to verify they fail**

Run:

```bash
python -m unittest tests.test_reminders -v
```

Expected: FAIL because `water_buddy.services.reminders` does not exist.

- [ ] **Step 3: Implement reminder scheduler**

Create `water_buddy/services/reminders.py`:

```python
"""Pure reminder scheduling decisions for Water Buddy."""
from __future__ import annotations

import datetime as dt
from typing import Any


class ReminderScheduler:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    def next_reminder_time(self, now: dt.datetime | None = None, minutes: int | None = None) -> dt.datetime:
        base = now or dt.datetime.now()
        delay = minutes if minutes is not None else int(self.cfg.get("interval_minutes", 45))
        return base + dt.timedelta(minutes=max(1, delay))

    def in_quiet_hours(self, now: dt.datetime | None = None) -> bool:
        if not self.cfg.get("quiet_hours_enabled"):
            return False
        current = (now or dt.datetime.now()).time()
        try:
            start = dt.datetime.strptime(str(self.cfg.get("quiet_hours_start")), "%H:%M").time()
            end = dt.datetime.strptime(str(self.cfg.get("quiet_hours_end")), "%H:%M").time()
        except ValueError:
            return False
        if start <= end:
            return start <= current <= end
        return current >= start or current <= end

    def should_fire(self, now: dt.datetime | None = None, paused_today: bool = False, ignore_quiet: bool = False) -> bool:
        if paused_today:
            return False
        if ignore_quiet:
            return True
        return not self.in_quiet_hours(now)

    def status_label(self, now: dt.datetime, next_time: dt.datetime | None, paused_today: bool) -> str:
        if paused_today:
            return "Status: Paused Today"
        if self.in_quiet_hours(now):
            return "Status: Quiet Hours (No reminders)"
        if next_time is None:
            return "Next Reminder: Not scheduled"
        if now >= next_time:
            return "Next Reminder: Due now / Triggering..."
        diff = int((next_time - now).total_seconds())
        mins, secs = divmod(diff, 60)
        time_str = next_time.strftime("%I:%M %p").lstrip("0")
        return f"Next Reminder in: {mins}m {secs}s (at {time_str})"
```

- [ ] **Step 4: Run tests and commit**

Run:

```bash
python -m unittest tests.test_reminders -v
```

Expected: `Ran 5 tests` and `OK`.

Commit:

```bash
git add water_buddy/services/reminders.py tests/test_reminders.py
git commit -m "feat: extract reminder scheduling"
```

---

### Task 6: Wire Services into `WaterBuddyApp`

**Files:**
- Modify: `water_buddy/main.py`
- Modify: `water_buddy/ui/settings.py`
- Create: `tests/test_app_integration.py`

- [ ] **Step 1: Write focused integration tests for service wiring without starting Tk**

Create `tests/test_app_integration.py`:

```python
import datetime as dt
import unittest

from water_buddy.services.reminders import ReminderScheduler


class TestAppIntegrationDecisions(unittest.TestCase):
    def test_status_label_keeps_legacy_tray_prefix_compatible(self):
        scheduler = ReminderScheduler({"quiet_hours_enabled": False})
        now = dt.datetime(2026, 7, 7, 10, 0)
        next_time = dt.datetime(2026, 7, 7, 10, 1)

        label = scheduler.status_label(now, next_time, paused_today=False)

        self.assertEqual(label, "Next Reminder in: 1m 0s (at 10:01 AM)")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Modify imports and initialization in `water_buddy/main.py`**

Add these imports near the current service imports:

```python
from water_buddy.services.diagnostics import Diagnostics
from water_buddy.services.paths import AppPaths
from water_buddy.services.reminders import ReminderScheduler
```

In `WaterBuddyApp.__init__`, replace the first lines with:

```python
self.paths = AppPaths.default()
self.paths.ensure_dirs()
self.diagnostics = Diagnostics(self.paths)
self.logger = self.diagnostics.configure_logging()
self.cfg = cfgmod.load_config()
self.reminders = ReminderScheduler(self.cfg)
self.root = tk.Tk()
self.root.withdraw()
```

Replace startup path calculation with:

```python
root_main = str(self.paths.root_main_path)
self.startup_status = startup.enable_startup(root_main) if self.cfg.get("start_with_windows") else startup.disable_startup()
if self.startup_status.state == "error":
    self.diagnostics.warning(self.startup_status.message)
```

- [ ] **Step 3: Replace quiet-hours and scheduling methods in `water_buddy/main.py`**

Replace `_in_quiet_hours`:

```python
def _in_quiet_hours(self):
    return self.reminders.in_quiet_hours(dt.datetime.now())
```

Replace `_schedule_next_reminder` body:

```python
if self._reminder_job:
    try:
        self.root.after_cancel(self._reminder_job)
    except tk.TclError:
        pass
minutes = minutes if minutes is not None else self.cfg["interval_minutes"]
self._next_reminder_time = self.reminders.next_reminder_time(dt.datetime.now(), minutes)
self._reminder_job = self.root.after(int(minutes * 60 * 1000), self._fire_reminder)
self._update_tray_title()
```

Replace the first condition in `_fire_reminder`:

```python
if not self.reminders.should_fire(dt.datetime.now(), paused_today=self.paused_today, ignore_quiet=ignore_quiet):
    self._schedule_next_reminder()
    return
```

Replace `_get_timer_status_label`:

```python
def _get_timer_status_label(self, item=None):
    return "⏱ " + self.reminders.status_label(
        dt.datetime.now(),
        getattr(self, "_next_reminder_time", None),
        paused_today=self.paused_today,
    )
```

- [ ] **Step 4: Refresh scheduler and startup status on settings apply**

In `_apply_settings`, after `self.cfg = new_cfg`, add:

```python
self.reminders = ReminderScheduler(self.cfg)
```

Replace startup path calculation in `_apply_settings` with:

```python
root_main = str(self.paths.root_main_path)
self.startup_status = startup.enable_startup(root_main) if self.cfg.get("start_with_windows") else startup.disable_startup()
if self.startup_status.state == "error":
    self.diagnostics.warning(self.startup_status.message)
```

- [ ] **Step 5: Run all tests and commit**

Run:

```bash
python -m unittest discover -s tests -v
```

Expected: all tests pass. No test should write to repo-root `config.json` or `stats.json`.

Commit:

```bash
git add water_buddy/main.py water_buddy/ui/settings.py tests/test_app_integration.py
git commit -m "feat: wire robust services into app"
```

---

### Task 7: Documentation and Final Verification

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README data-location and test sections**

Add this under Installation/Setup after the first-run note:

```markdown
### User Data Location

Water Buddy stores personal settings and hydration stats in your Windows user profile:

- Settings: `%APPDATA%/WaterBuddy/config.json`
- Stats: `%APPDATA%/WaterBuddy/stats.json`
- Logs: `%LOCALAPPDATA%/WaterBuddy/logs/waterbuddy.log`

If older root-level `config.json` or `stats.json` files exist from development builds, Water Buddy copies them into the app-data folder on first launch and leaves the originals untouched.
```

Replace the Running Tests section with:

```markdown
## Running Tests

Water Buddy includes unit coverage for storage migration, safe JSON writes, stats, reminders, startup command construction, and sprite fallback behavior:

```bash
python -m unittest discover -s tests -v
```

The tests use temporary directories for config and stats. They do not mutate your real Water Buddy data.
```
```

- [ ] **Step 2: Run final test suite**

Run:

```bash
python -m unittest discover -s tests -v
```

Expected: all tests pass.

- [ ] **Step 3: Check git status and root data files**

Run:

```bash
git -c core.excludesfile= status --short
```

Expected: only intended source, test, and README changes are listed before commit.

Run:

```bash
python -c "import json; print(json.load(open('stats.json', encoding='utf-8')))"
```

Expected: current local stats print without being changed by tests.

- [ ] **Step 4: Commit docs**

Commit:

```bash
git add README.md
git commit -m "docs: document robust data storage"
```

---

## Final Acceptance Checklist

- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] Tests do not mutate root `stats.json`.
- [ ] New app-data paths are used by config and stats wrappers.
- [ ] Legacy root files are copied into app data only when app-data files do not exist.
- [ ] Corrupt primary JSON can recover from `.bak`.
- [ ] Startup enable/disable returns structured status.
- [ ] Reminder scheduling has pure unit tests.
- [ ] Existing Tkinter overlay behavior remains available.
- [ ] README documents data locations and test isolation.
