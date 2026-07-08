"""Tracks daily drink counts, streaks, and history."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


DATA_PATH = str(AppPaths.default().stats_path)
_DEFAULT_STORE: StatsStore | None = None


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
