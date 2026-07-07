"""Config storage for Water Buddy. Settings live in config.json in the project root."""
import json
import os

# Root project directory is two levels above water_buddy/services/
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config.json")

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
    "overlay_mode": "slide_in_overlay",  # 'slide_in_overlay' (default) or 'desktop_pet' (optional)
    "character_source": "default",       # 'default' or 'custom'
    "custom_sprites_path": "assets/custom",
    "slide_speed": 15,                   # pixels per animation step
}


def load_config():
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULTS.copy())
        return DEFAULTS.copy()
    try:
        with open(CONFIG_PATH, "r") as f:
            cfg = json.load(f)
        merged = DEFAULTS.copy()
        merged.update(cfg)
        return merged
    except (json.JSONDecodeError, OSError):
        return DEFAULTS.copy()


def save_config(cfg):
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)
