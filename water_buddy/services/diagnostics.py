"""Logging, runtime environment summary, and lightweight diagnostics for Water Buddy."""
from __future__ import annotations

import logging
import os
import platform
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from water_buddy import __version__
from water_buddy.services.paths import AppPaths


@dataclass(frozen=True)
class DiagnosticEvent:
    level: str
    message: str
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))


class Diagnostics:
    def __init__(self, paths: AppPaths | None = None, max_events: int = 50):
        self.paths = paths or AppPaths.default()
        self.events: deque[DiagnosticEvent] = deque(maxlen=max_events)
        self.logger = logging.getLogger("water_buddy")
        self._handler: logging.FileHandler | None = None

    def configure_logging(self) -> logging.Logger:
        self.paths.ensure_dirs()
        self.logger.setLevel(logging.INFO)
        target = os.path.normcase(os.path.abspath(str(self.paths.log_path)))
        if not any(
            os.path.normcase(os.path.abspath(base)) == target
            for h in self.logger.handlers
            if (base := getattr(h, "baseFilename", None))
        ):
            handler = logging.FileHandler(str(self.paths.log_path), encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            self.logger.addHandler(handler)
            self._handler = handler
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

    def clear_events(self) -> None:
        self.events.clear()

    def read_log_tail(self, max_lines: int = 60) -> list[str]:
        log_path = Path(self.paths.log_path)
        if not log_path.exists():
            return []
        try:
            with log_path.open("r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            return [line.rstrip("\n") for line in lines[-max(1, max_lines):]]
        except OSError:
            return []

    def system_summary(self, active_backend: str = "unknown") -> dict[str, Any]:
        return {
            "app_version": __version__,
            "python_version": platform.python_version(),
            "platform": f"{platform.system()} {platform.release()}",
            "executable": sys.executable,
            "active_backend": active_backend,
            "config_path": str(self.paths.config_path),
            "stats_path": str(self.paths.stats_path),
            "log_path": str(self.paths.log_path),
            "cache_dir": str(self.paths.cache_dir),
            "config_exists": self.paths.config_path.exists(),
            "stats_exists": self.paths.stats_path.exists(),
            "log_exists": self.paths.log_path.exists(),
        }

    def close(self) -> None:
        if self._handler is not None:
            try:
                self._handler.flush()
                self._handler.close()
                self.logger.removeHandler(self._handler)
            except Exception:
                pass
            self._handler = None
