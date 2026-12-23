"""Pure reminder scheduling, quiet-hours, wake recovery, and hydration pace logic."""
from __future__ import annotations

import datetime as dt
import random
from typing import Any


_HYDRATE_MESSAGES: tuple[str, ...] = (
    "Time for a quick sip!",
    "Your brain loves a fresh glass of water.",
    "Stretch your shoulders and hydrate!",
    "Small sips add up to big energy.",
    "Water break with {name}!",
    "Keep that clear focus flowing.",
    "Refill check — grab a cool sip!",
)

_GOAL_DONE_MESSAGES: tuple[str, ...] = (
    "Daily goal crushed! Keep sipping lightly.",
    "Amazing hydration today — bonus sip?",
    "{name} is proud! You hit your goal.",
)


class ReminderScheduler:
    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg

    def next_reminder_time(self, now: dt.datetime | None = None, minutes: int | None = None) -> dt.datetime:
        base = now or dt.datetime.now()
        delay = minutes if minutes is not None else int(self.cfg.get("interval_minutes", 45))
        return base + dt.timedelta(minutes=max(1, delay))

    def is_paused(self, now: dt.datetime | None = None, paused_today: bool = False, pause_until_date: str | None = None) -> bool:
        if paused_today:
            return True
        if pause_until_date:
            today_iso = (now or dt.datetime.now()).date().isoformat()
            return str(pause_until_date) >= today_iso
        return False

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

    def quiet_hours_end_time(self, now: dt.datetime | None = None) -> dt.datetime | None:
        if not self.in_quiet_hours(now):
            return None
        base = now or dt.datetime.now()
        try:
            end_t = dt.datetime.strptime(str(self.cfg.get("quiet_hours_end")), "%H:%M").time()
        except ValueError:
            return None
        candidate = dt.datetime.combine(base.date(), end_t)
        if candidate <= base:
            candidate += dt.timedelta(days=1)
        return candidate

    def should_fire(
        self,
        now: dt.datetime | None = None,
        paused_today: bool = False,
        ignore_quiet: bool = False,
        pause_until_date: str | None = None,
    ) -> bool:
        if self.is_paused(now, paused_today=paused_today, pause_until_date=pause_until_date):
            return False
        if ignore_quiet:
            return True
        return not self.in_quiet_hours(now)

    def is_due(
        self,
        now: dt.datetime,
        next_time: dt.datetime | None,
        paused_today: bool = False,
        pause_until_date: str | None = None,
    ) -> bool:
        """Wall-clock safe check used by the 1s heartbeat timer (survives sleep/hibernate)."""
        if next_time is None:
            return False
        if not self.should_fire(now, paused_today=paused_today, pause_until_date=pause_until_date):
            return False
        return now >= next_time

    def format_remaining(self, now: dt.datetime, next_time: dt.datetime | None) -> tuple[int, int]:
        if next_time is None or now >= next_time:
            return (0, 0)
        diff = int((next_time - now).total_seconds())
        return divmod(diff, 60)

    def status_label(
        self,
        now: dt.datetime,
        next_time: dt.datetime | None,
        paused_today: bool,
        pause_until_date: str | None = None,
    ) -> str:
        if self.is_paused(now, paused_today=paused_today, pause_until_date=pause_until_date):
            return "Status: Paused Today"
        if self.in_quiet_hours(now):
            end_dt = self.quiet_hours_end_time(now)
            if end_dt is not None:
                end_str = end_dt.strftime("%I:%M %p").lstrip("0")
                return f"Status: Quiet Hours (until {end_str})"
            return "Status: Quiet Hours (No reminders)"
        if next_time is None:
            return "Next Reminder: Not scheduled"
        if now >= next_time:
            return "Next Reminder: Due now / Triggering..."
        mins, secs = self.format_remaining(now, next_time)
        time_str = next_time.strftime("%I:%M %p").lstrip("0")
        return f"Next Reminder in: {mins}m {secs}s (at {time_str})"

    def get_reminder_message(
        self,
        today_count: int,
        goal: int,
        streak: int = 0,
        character_name: str | None = None,
        seed: int | None = None,
    ) -> str:
        name = character_name or self.cfg.get("character_name", "Dripsy")
        rng = random.Random(seed) if seed is not None else random
        if today_count >= max(1, goal):
            tmpl = rng.choice(_GOAL_DONE_MESSAGES)
        else:
            tmpl = rng.choice(_HYDRATE_MESSAGES)
        return tmpl.format(name=name, count=today_count, goal=goal, streak=streak)

    def get_pace_status(
        self,
        now: dt.datetime,
        today_count: int,
        goal: int,
    ) -> tuple[str, str]:
        """Return (short_label, status_kind) where status_kind in {'done', 'ahead', 'track', 'behind'}."""
        goal = max(1, int(goal))
        if today_count >= goal:
            return ("Daily goal reached!", "done")
        # Default waking window 07:00 - 23:00 (or inverse of quiet hours)
        start_h, end_h = 7, 23
        if self.cfg.get("quiet_hours_enabled"):
            try:
                end_t = dt.datetime.strptime(str(self.cfg.get("quiet_hours_end")), "%H:%M").time()
                start_t = dt.datetime.strptime(str(self.cfg.get("quiet_hours_start")), "%H:%M").time()
                if end_t.hour < start_t.hour:
                    start_h, end_h = end_t.hour, start_t.hour
            except ValueError:
                pass
        span = max(1.0, float(end_h - start_h))
        elapsed = max(0.0, min(span, (now.hour + now.minute / 60.0) - start_h))
        expected = goal * (elapsed / span)
        diff = today_count - expected
        if diff >= 0.75:
            return ("Ahead of pace", "ahead")
        if diff >= -0.75:
            return ("Right on track", "track")
        needed = max(1, int(round(-diff)))
        return (f"{needed} glass{'es' if needed > 1 else ''} behind pace", "behind")
