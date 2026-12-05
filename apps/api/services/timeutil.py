"""Local time for traders: Africa/Harare.

Zimbabwe keeps Central Africa Time, UTC+2, all year with no daylight saving, so a fixed
offset is exact. It is used instead of ``ZoneInfo("Africa/Harare")`` so the API does not
depend on a tz database being present in a slim container image.

Everything stored in the database is UTC. These helpers only decide which calendar day or
month an instant belongs to, and they always hand back UTC instants for queries and storage.
"""

from __future__ import annotations

import re
from calendar import monthrange
from datetime import UTC, datetime, timedelta, timezone

LOCAL_TZ = timezone(timedelta(hours=2), "CAT")

MONTH_FORMAT_HINT = "month must be YYYY-MM, for example 2026-11"

_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_LAST_INSTANT = timedelta(microseconds=1)


def to_local(moment: datetime) -> datetime:
    """An instant in trader-local time. Naive values are UTC (SQLite returns them that way)."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(LOCAL_TZ)


def local_month_key(moment: datetime) -> str:
    return to_local(moment).strftime("%Y-%m")


def parse_month(value: str) -> tuple[int, int]:
    """Read "YYYY-MM" strictly. Raises ValueError with a message fit to show a user."""
    match = _MONTH_RE.match(value.strip())
    if not match or int(match.group(1)) < 2000:
        raise ValueError(MONTH_FORMAT_HINT)
    return int(match.group(1)), int(match.group(2))


def month_label(year: int, month: int) -> str:
    return f"{_MONTH_NAMES[month - 1]} {year}"


def days_in_month(year: int, month: int) -> int:
    return monthrange(year, month)[1]


def month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    """First and last instant of a local calendar month, as UTC datetimes.

    The end is the last microsecond of the month, not the first of the next one, so that an
    inclusive ``occurred_at <= end`` filter and a printed end date both stay inside the month.
    """
    start = datetime(year, month, 1, tzinfo=LOCAL_TZ)
    next_start = (
        datetime(year + 1, 1, 1, tzinfo=LOCAL_TZ)
        if month == 12
        else datetime(year, month + 1, 1, tzinfo=LOCAL_TZ)
    )
    return start.astimezone(UTC), (next_start - _LAST_INSTANT).astimezone(UTC)


def is_future_month(year: int, month: int, now: datetime | None = None) -> bool:
    today = to_local(now or datetime.now(UTC))
    return (year, month) > (today.year, today.month)


def calendar_month_of_period(start: datetime, end: datetime) -> tuple[int, int] | None:
    """The (year, month) a period covers exactly, or None for any other period.

    This is how a statement made for a chosen month is told apart from a rolling one without
    a schema change: its period is exactly ``month_bounds`` of one month.
    """
    local_start = to_local(start)
    year, month = local_start.year, local_start.month
    expected_start, expected_end = month_bounds(year, month)
    if to_local(start) == expected_start and to_local(end) == expected_end:
        return year, month
    return None
