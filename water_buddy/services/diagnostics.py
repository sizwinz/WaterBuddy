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
