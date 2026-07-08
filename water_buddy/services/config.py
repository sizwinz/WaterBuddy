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
_DEFAULT_STORE: ConfigStore | None = None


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
