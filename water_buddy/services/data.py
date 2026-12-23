"""Tracks daily drink counts, streaks, timestamped drink events, analytics, and CSV export."""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from water_buddy.services.paths import AppPaths
from water_buddy.services.storage import JsonStore, copy_if_missing


DATA_PATH = str(AppPaths.default().stats_path)
_DEFAULT_STORE: StatsStore | None = None


class StatsStore:
    def __init__(self, paths: AppPaths | None = None):
        self.paths = paths or AppPaths.default()
        self.json_store = JsonStore(self.paths.stats_path)
        self.events_store = JsonStore(self.paths.events_path)
        self.migrated_from_legacy = False

    def load(self) -> dict[str, int]:
        self.paths.ensure_dirs()
        self.migrated_from_legacy = copy_if_missing(self.paths.legacy_stats_path, self.paths.stats_path)
        result = self.json_store.load({})
        return self._clean(result.data)

    def save(self, data: dict[str, int]) -> None:
        self.paths.ensure_dirs()
        self.json_store.save(self._clean(data))

    def _load_events(self) -> dict[str, list[dict[str, Any]]]:
        res = self.events_store.load({})
        out: dict[str, list[dict[str, Any]]] = {}
        for day_key, entries in (res.data or {}).items():
            if isinstance(entries, list):
                out[str(day_key)] = [e for e in entries if isinstance(e, dict)]
        return out

    def _save_events(self, events: dict[str, list[dict[str, Any]]]) -> None:
        self.paths.ensure_dirs()
        # Keep only the most recent 90 days of granular event timestamps
        cutoff = (date.today() - timedelta(days=90)).isoformat()
        trimmed = {k: v for k, v in events.items() if k >= cutoff and v}
        self.events_store.save(trimmed)

    def log_drink(self, amount: int = 1, label: str | None = None, now: datetime | None = None) -> int:
        qty = max(1, int(amount))
        ts = now or datetime.now()
        today_key = ts.date().isoformat()
        data = self.load()
        data[today_key] = data.get(today_key, 0) + qty
        self.save(data)

        events = self._load_events()
        entries = events.setdefault(today_key, [])
        entries.append({
            "time": ts.strftime("%H:%M"),
            "amount": qty,
            "label": label or (f"{qty} glass" if qty == 1 else f"{qty} glasses"),
        })
        self._save_events(events)
        return data[today_key]

    def undo_last_drink(self, target_date: date | None = None) -> int:
        today_key = (target_date or date.today()).isoformat()
        data = self.load()
        current = data.get(today_key, 0)
        if current <= 0:
            return 0

        events = self._load_events()
        entries = events.get(today_key, [])
        remove_amt = 1
        if entries:
            last = entries.pop()
            try:
                remove_amt = max(1, int(last.get("amount", 1)))
            except (TypeError, ValueError):
                remove_amt = 1
            events[today_key] = entries
            self._save_events(events)

        new_val = max(0, current - remove_amt)
        data[today_key] = new_val
        self.save(data)
        return new_val

    def reset_today(self, target_date: date | None = None) -> None:
        today_key = (target_date or date.today()).isoformat()
        data = self.load()
        data[today_key] = 0
        self.save(data)
        events = self._load_events()
        if today_key in events:
            events.pop(today_key, None)
            self._save_events(events)

    def get_today_count(self, target_date: date | None = None) -> int:
        return self.load().get((target_date or date.today()).isoformat(), 0)

    def get_today_events(self, target_date: date | None = None) -> list[dict[str, Any]]:
        key = (target_date or date.today()).isoformat()
        return list(self._load_events().get(key, []))

    def get_streak(self, daily_goal: int, today: date | None = None) -> int:
        """Count consecutive goal-met days ending today (strict, backwards-compatible)."""
        data = self.load()
        streak = 0
        day = today or date.today()
        goal = max(1, int(daily_goal))
        while data.get(day.isoformat(), 0) >= goal:
            streak += 1
            day -= timedelta(days=1)
        return streak

    def get_active_streak(self, daily_goal: int, today: date | None = None) -> int:
        """Count active streak without penalizing users before they finish today's goal."""
        data = self.load()
        cur = today or date.today()
        goal = max(1, int(daily_goal))
        # If today isn't complete yet, start checking from yesterday
        day = cur if data.get(cur.isoformat(), 0) >= goal else (cur - timedelta(days=1))
        streak = 0
        while data.get(day.isoformat(), 0) >= goal:
            streak += 1
            day -= timedelta(days=1)
        return streak

    def get_best_streak(self, daily_goal: int) -> int:
        data = self.load()
        goal = max(1, int(daily_goal))
        qualifying: list[date] = []
        for k, v in data.items():
            if v >= goal:
                try:
                    qualifying.append(date.fromisoformat(k))
                except ValueError:
                    continue
        if not qualifying:
            return 0
        qualifying.sort()
        best = 1
        run = 1
        for prev, curr in zip(qualifying, qualifying[1:]):
            if (curr - prev).days == 1:
                run += 1
                if run > best:
                    best = run
            else:
                run = 1
        return best

    def get_history(self, days: int = 7, today: date | None = None) -> list[tuple[str, int]]:
        data = self.load()
        result: list[tuple[str, int]] = []
        day = today or date.today()
        for _ in range(max(1, int(days))):
            key = day.isoformat()
            result.append((key, data.get(key, 0)))
            day -= timedelta(days=1)
        return list(reversed(result))

    def get_weekly_average(self, days: int = 7, today: date | None = None) -> float:
        hist = self.get_history(days=days, today=today)
        if not hist:
            return 0.0
        return sum(val for _, val in hist) / float(len(hist))

    def get_total_glasses(self) -> int:
        return sum(self.load().values())

    def get_goal_completion_rate(self, daily_goal: int, days: int = 30, today: date | None = None) -> float:
        goal = max(1, int(daily_goal))
        hist = self.get_history(days=days, today=today)
        if not hist:
            return 0.0
        met = sum(1 for _, val in hist if val >= goal)
        return (met / float(len(hist))) * 100.0

    def export_csv(self, output_path: str | Path, glass_ml: int = 250) -> Path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        data = self.load()
        with out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["date", "glasses", "estimated_ml"])
            for day_key in sorted(data.keys()):
                cnt = data[day_key]
                writer.writerow([day_key, cnt, cnt * int(glass_ml)])
        return out

    @staticmethod
    def _clean(raw: dict[str, Any]) -> dict[str, int]:
        clean: dict[str, int] = {}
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
