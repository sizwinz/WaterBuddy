"""Pure reminder scheduling decisions for Water Buddy."""
from __future__ import annotations

import datetime as dt
from typing import Any


class ReminderScheduler:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    def next_reminder_time(self, now: dt.datetime | None = None, minutes: int | None = None) -> dt.datetime:
        base = now or dt.datetime.now()
        delay = minutes if minutes is not None else int(self.cfg.get("interval_minutes", 45))
        return base + dt.timedelta(minutes=max(1, delay))

    def in_quiet_hours(self, now: dt.datetime | None = None) -> bool:
        if not self.cfg.get("quiet_hours_enabled"):
            return False
        current = (now or dt.datetime.now()).time()
        try:
            start = dt.datetime.strptime(str(self.cfg.get("quiet_hours_start")), "%H:%M").time()
            end = dt.datetime.strptime(str(self.cfg.get("quiet_hours_end")), "%H:%M").time()
        except ValueError:
            return False
        if start <= end:
            return start <= current <= end
        return current >= start or current <= end

    def should_fire(self, now: dt.datetime | None = None, paused_today: bool = False, ignore_quiet: bool = False) -> bool:
        if paused_today:
            return False
        if ignore_quiet:
            return True
        return not self.in_quiet_hours(now)

    def status_label(self, now: dt.datetime, next_time: dt.datetime | None, paused_today: bool) -> str:
        if paused_today:
            return "Status: Paused Today"
        if self.in_quiet_hours(now):
            return "Status: Quiet Hours (No reminders)"
        if next_time is None:
            return "Next Reminder: Not scheduled"
        if now >= next_time:
            return "Next Reminder: Due now / Triggering..."
        diff = int((next_time - now).total_seconds())
        mins, secs = divmod(diff, 60)
        time_str = next_time.strftime("%I:%M %p").lstrip("0")
        return f"Next Reminder in: {mins}m {secs}s (at {time_str})"
