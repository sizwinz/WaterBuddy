"""Config storage, validation, and recovery for Water Buddy."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from water_buddy.graphics.character import ACCESSORY_IDS, normalize_hex_color
from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


DEFAULTS: dict[str, Any] = {
    "interval_minutes": 45,
    "snooze_minutes": 10,
    "auto_snooze_seconds": 120,
    "daily_goal_glasses": 8,
    "glass_ml": 250,
    "bottle_ml": 500,
    "sound_enabled": True,
    "sound_style": "droplet",
    "start_with_windows": True,
    "quiet_hours_enabled": True,
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "07:00",
    "pause_until_date": None,
    "character_name": "Dripsy",
    "character_scale": 1.0,
    "character_x": None,
    "character_y": None,
    "character_color": "#4CC3F7",
    "character_accessory": "leaf",
    "show_hydration_in_mascot": True,
    "show_speech_bubble_in_overlay": True,
    "overlay_mode": "slide_in_overlay",
    "character_source": "default",
    "custom_sprites_path": "assets/custom",
    "slide_speed": 15,
    "theme_mode": "dark",
    "ui_backend": "auto",
}

VALID_SOUND_STYLES = frozenset({"droplet", "chime", "gentle", "system"})
VALID_THEMES = frozenset({"dark", "light"})
VALID_UI_BACKENDS = frozenset({"auto", "qt", "tk"})
VALID_OVERLAY_MODES = frozenset({"slide_in_overlay", "desktop_pet"})
VALID_SOURCES = frozenset({"default", "custom"})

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
            self.last_recovery_message = (
                f"Recovered config from {result.source} at {datetime.now().isoformat(timespec='seconds')}"
                + (f" ({result.error})" if result.error else "")
            )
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
        cfg["auto_snooze_seconds"] = _bounded_int(cfg.get("auto_snooze_seconds"), DEFAULTS["auto_snooze_seconds"], 15, 600)
        cfg["daily_goal_glasses"] = _bounded_int(cfg.get("daily_goal_glasses"), DEFAULTS["daily_goal_glasses"], 1, 50)
        cfg["glass_ml"] = _bounded_int(cfg.get("glass_ml"), DEFAULTS["glass_ml"], 50, 1000)
        cfg["bottle_ml"] = _bounded_int(cfg.get("bottle_ml"), DEFAULTS["bottle_ml"], 100, 2000)
        cfg["slide_speed"] = _bounded_int(cfg.get("slide_speed"), DEFAULTS["slide_speed"], 5, 60)
        cfg["character_scale"] = _bounded_float(cfg.get("character_scale"), DEFAULTS["character_scale"], 0.5, 3.0)
        cfg["sound_enabled"] = _parse_bool(cfg.get("sound_enabled"), DEFAULTS["sound_enabled"])
        cfg["sound_style"] = cfg.get("sound_style") if cfg.get("sound_style") in VALID_SOUND_STYLES else DEFAULTS["sound_style"]
        cfg["start_with_windows"] = _parse_bool(cfg.get("start_with_windows"), DEFAULTS["start_with_windows"])
        cfg["quiet_hours_enabled"] = _parse_bool(cfg.get("quiet_hours_enabled"), DEFAULTS["quiet_hours_enabled"])
        cfg["quiet_hours_start"] = _time_or_default(cfg.get("quiet_hours_start"), DEFAULTS["quiet_hours_start"])
        cfg["quiet_hours_end"] = _time_or_default(cfg.get("quiet_hours_end"), DEFAULTS["quiet_hours_end"])
        cfg["pause_until_date"] = _date_or_none(cfg.get("pause_until_date"))
        name = str(cfg.get("character_name") or DEFAULTS["character_name"]).strip()
        cfg["character_name"] = name[:24] if name else DEFAULTS["character_name"]
        cfg["overlay_mode"] = cfg.get("overlay_mode") if cfg.get("overlay_mode") in VALID_OVERLAY_MODES else DEFAULTS["overlay_mode"]
        cfg["character_source"] = cfg.get("character_source") if cfg.get("character_source") in VALID_SOURCES else DEFAULTS["character_source"]
        cfg["character_accessory"] = cfg.get("character_accessory") if cfg.get("character_accessory") in ACCESSORY_IDS else DEFAULTS["character_accessory"]
        cfg["show_hydration_in_mascot"] = _parse_bool(cfg.get("show_hydration_in_mascot"), DEFAULTS["show_hydration_in_mascot"])
        cfg["show_speech_bubble_in_overlay"] = _parse_bool(cfg.get("show_speech_bubble_in_overlay"), DEFAULTS["show_speech_bubble_in_overlay"])
        cfg["custom_sprites_path"] = str(cfg.get("custom_sprites_path") or DEFAULTS["custom_sprites_path"])
        cfg["character_color"] = normalize_hex_color(cfg.get("character_color"), DEFAULTS["character_color"])
        cfg["character_x"] = _optional_int(cfg.get("character_x"))
        cfg["character_y"] = _optional_int(cfg.get("character_y"))
        cfg["theme_mode"] = cfg.get("theme_mode") if cfg.get("theme_mode") in VALID_THEMES else DEFAULTS["theme_mode"]
        cfg["ui_backend"] = cfg.get("ui_backend") if cfg.get("ui_backend") in VALID_UI_BACKENDS else DEFAULTS["ui_backend"]
        return cfg


def _parse_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off"}:
            return False
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def _bounded_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if minimum <= parsed <= maximum else default


def _bounded_float(value: Any, default: float, minimum: int | float, maximum: int | float) -> float:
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
    text = str(value).strip()
    try:
        datetime.strptime(text, "%H:%M")
    except ValueError:
        return default
    return text


def _date_or_none(value: Any) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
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
