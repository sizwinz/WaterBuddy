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
