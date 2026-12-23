"""Safe atomic, thread-safe JSON persistence helpers for Water Buddy."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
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
        self._lock = threading.RLock()

    def load(self, default: dict[str, Any]) -> LoadResult:
        with self._lock:
            if not self.path.exists():
                return LoadResult(dict(default), "default")
            try:
                return LoadResult(self._read_json(self.path), "primary")
            except (json.JSONDecodeError, ValueError, OSError) as exc:
                if self.backup_path.exists():
                    try:
                        return LoadResult(self._read_json(self.backup_path), "backup", recovered=True, error=str(exc))
                    except (json.JSONDecodeError, ValueError, OSError):
                        pass
                return LoadResult(dict(default), "default", recovered=True, error=str(exc))

    def save(self, data: dict[str, Any]) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                try:
                    self._read_json(self.path)
                    shutil.copy2(self.path, self.backup_path)
                except (json.JSONDecodeError, ValueError, OSError):
                    pass
            fd, temp_name = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
            temp_path = Path(temp_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                    f.write("\n")
                    f.flush()
                    try:
                        os.fsync(f.fileno())
                    except OSError:
                        pass
                os.replace(temp_path, self.path)
            finally:
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        pass

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("Root element is not a JSON object")
        return data


def copy_if_missing(source: Path, target: Path) -> bool:
    source = Path(source)
    target = Path(target)
    if not source.exists() or target.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return True
