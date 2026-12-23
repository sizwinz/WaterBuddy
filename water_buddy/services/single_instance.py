"""Lightweight PID-aware single-instance lock for Water Buddy."""
from __future__ import annotations

import os
from pathlib import Path


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


class SingleInstanceLock:
    def __init__(self, lock_path: Path):
        self.lock_path = Path(lock_path)
        self.acquired = False

    def acquire(self) -> bool:
        """Attempt to acquire lock. Fails open if directory is unwritable."""
        try:
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            if self.lock_path.exists():
                try:
                    existing_pid = int(self.lock_path.read_text(encoding="utf-8").strip())
                except (ValueError, OSError):
                    existing_pid = -1
                if existing_pid == os.getpid():
                    self.acquired = True
                    return True
                if existing_pid > 0 and _pid_is_alive(existing_pid):
                    return False
                # Stale lock from crashed process
                try:
                    self.lock_path.unlink()
                except OSError:
                    pass
            self.lock_path.write_text(str(os.getpid()), encoding="utf-8")
            self.acquired = True
            return True
        except OSError:
            return True

    def release(self) -> None:
        if not self.acquired:
            return
        try:
            if self.lock_path.exists():
                try:
                    pid = int(self.lock_path.read_text(encoding="utf-8").strip())
                except (ValueError, OSError):
                    pid = os.getpid()
                if pid == os.getpid():
                    self.lock_path.unlink()
        except OSError:
            pass
        finally:
            self.acquired = False
