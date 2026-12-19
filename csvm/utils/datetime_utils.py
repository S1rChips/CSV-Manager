"""Human friendly formatting for timestamps and durations."""

from __future__ import annotations

import datetime as _dt
from typing import Optional


class TimestampFormatter:
    """Renders timestamps consistently across panel and logs."""

    @staticmethod
    def iso(value: Optional[_dt.datetime] = None) -> str:
        """Return an ISO-8601 UTC timestamp string."""
        moment = value or _dt.datetime.now(timezone_utc())
        return moment.astimezone(timezone_utc()).isoformat()

    @staticmethod
    def short(value: Optional[_dt.datetime]) -> str:
        """Return a compact ``YYYY-MM-DD HH:MM`` representation."""
        if value is None:
            return "-"
        return value.strftime("%Y-%m-%d %H:%M")


def timezone_utc() -> _dt.timezone:
    """Return the UTC timezone instance (kept here to avoid import cycles)."""
    return _dt.timezone.utc


class UptimeFormatter:
    """Turns second counts into readable duration text."""

    @staticmethod
    def format_seconds(total: Optional[float]) -> str:
        """Format seconds as ``Xd Xh Xm`` or ``Xs``."""
        if total is None or total < 0:
            return "-"
        seconds = int(total)
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, secs = divmod(rem, 60)
        if days:
            return f"{days}d {hours}h {minutes}m"
        if hours:
            return f"{hours}h {minutes}m"
        if minutes:
            return f"{minutes}m {secs}s"
        return f"{secs}s"
