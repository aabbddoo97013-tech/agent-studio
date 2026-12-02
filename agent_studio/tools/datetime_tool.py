"""Real clock: current date/time in any IANA timezone."""
from __future__ import annotations

from datetime import datetime, timezone as _utc
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .. import config
from . import Tool

_AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def current_datetime(timezone: str | None = None) -> str:
    """``timezone`` is an IANA name (the parameter name matches the tool schema)."""
    tz_name = (timezone or config.DEFAULT_TIMEZONE).strip()
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return f"ERROR: unknown timezone '{tz_name}'. Use an IANA name such as 'Africa/Algiers', 'Europe/Paris', 'Asia/Tokyo'."
    now = datetime.now(tz)
    utc = datetime.now(_utc.utc)
    day = now.weekday()
    return (
        f"🕒 {now:%Y-%m-%d} ({now:%A} / {_AR_DAYS[day]}) · {now:%H:%M:%S} "
        f"in {tz_name} ({now.tzname()}) · UTC {utc:%Y-%m-%d %H:%M}"
    )


DATETIME_TOOL = Tool(
    name="current_datetime",
    description=(
        "Get the REAL current date, weekday and time. Optional IANA timezone (e.g. 'Africa/Algiers', "
        "'Asia/Tokyo'). Always use this instead of guessing the date. / التاريخ والوقت الحاليان."
    ),
    parameters={
        "type": "object",
        "properties": {
            "timezone": {"type": "string", "description": "IANA timezone name; defaults to the user's timezone."}
        },
    },
    func=current_datetime,
    category="time",
)

__all__ = ["current_datetime", "DATETIME_TOOL"]
