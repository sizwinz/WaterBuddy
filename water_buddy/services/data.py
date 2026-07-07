"""Tracks daily drink counts, streaks, and history. Stored in stats.json in project root."""
import json
import os
from datetime import date, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_PATH = os.path.join(PROJECT_ROOT, "stats.json")


def _load():
    if not os.path.exists(DATA_PATH):
        return {}
    try:
        with open(DATA_PATH, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save(d):
    with open(DATA_PATH, "w") as f:
        json.dump(d, f, indent=2)


def log_drink(amount=1):
    """Record drink amount for today. Returns today's new total."""
    d = _load()
    today = date.today().isoformat()
    d[today] = d.get(today, 0) + amount
    _save(d)
    return d[today]


def get_today_count():
    d = _load()
    return d.get(date.today().isoformat(), 0)


def get_streak(daily_goal):
    """Consecutive days (ending today or yesterday) where the goal was hit."""
    d = _load()
    streak = 0
    day = date.today()
    while True:
        key = day.isoformat()
        if d.get(key, 0) >= daily_goal:
            streak += 1
            day -= timedelta(days=1)
        else:
            break
    return streak


def get_history(days=7):
    """Last `days` days as list of (iso_date, count), oldest first."""
    d = _load()
    result = []
    day = date.today()
    for _ in range(days):
        key = day.isoformat()
        result.append((key, d.get(key, 0)))
        day -= timedelta(days=1)
    return list(reversed(result))
