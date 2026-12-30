"""Filesystem paths for Water Buddy user data and bundled assets."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


APP_DIR_NAME = "WaterBuddy"


def _resolve_repo_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AppPaths:
    repo_root: Path
    config_dir: Path
    local_dir: Path

    @classmethod
    def default(cls) -> "AppPaths":
        repo_root = _resolve_repo_root()
        if sys.platform == "win32":
            roaming_base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
            local_base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        elif sys.platform == "darwin":
            roaming_base = Path.home() / "Library" / "Application Support"
            local_base = Path.home() / "Library" / "Caches"
        else:
            roaming_base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
            local_base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
        return cls.from_base_dirs(roaming_base, local_base, repo_root=repo_root)

    @classmethod
    def from_base_dirs(cls, roaming_base: Path, local_base: Path, repo_root: Path | None = None) -> "AppPaths":
        resolved_repo_root = Path(repo_root) if repo_root is not None else _resolve_repo_root()
        return cls(
            repo_root=resolved_repo_root,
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
    def events_path(self) -> Path:
        return self.config_dir / "drink_events.json"

    @property
    def log_path(self) -> Path:
        return self.local_dir / "logs" / "waterbuddy.log"

    @property
    def cache_dir(self) -> Path:
        return self.local_dir / "cache"

    @property
    def exports_dir(self) -> Path:
        return self.config_dir / "exports"

    @property
    def lock_path(self) -> Path:
        return self.local_dir / "waterbuddy.lock"

    @property
    def legacy_config_path(self) -> Path:
        return self.repo_root / "config.json"

    @property
    def legacy_stats_path(self) -> Path:
        return self.repo_root / "stats.json"

    @property
    def root_main_path(self) -> Path:
        return self.repo_root / "main.py"

    @property
    def branding_dir(self) -> Path:
        return self.repo_root / "assets" / "branding"

    @property
    def logo_path(self) -> Path:
        return self.branding_dir / "logo.png"

    @property
    def icon_path(self) -> Path:
        return self.branding_dir / "logo.ico"

    def ensure_dirs(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
