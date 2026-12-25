"""Date filters on saved dashboards.

A widget's SQL may use two placeholders, which the period picker above the
dashboard fills in:

    WHERE created_at >= {{date_from}} AND created_at < {{date_to}}

``{{date_from}}`` is the first day of the period and ``{{date_to}}`` the day
after its last day, so the same condition works for DATE and TIMESTAMP
columns. Each becomes a quoted 'YYYY-MM-DD' literal, which Postgres, MySQL
and ClickHouse all compare with dates and timestamps. A placeholder already
in quotes ('{{date_from}}') is filled the same way.

The dashboard keeps its default period in ``layout.date_filter``:
``{"default": "30d"}``. The web app does the same substitution
(apps/web/src/lib/dateFilter.ts); keep the two in step.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional

PRESETS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
DEFAULT = "30d"
LAYOUT_KEY = "date_filter"

_PLACEHOLDER = re.compile(r"'?\{\{\s*date_(from|to)\s*\}\}'?")


def uses_dates(sql: object) -> bool:
    return isinstance(sql, str) and _PLACEHOLDER.search(sql) is not None


def window(period: Optional[str] = None, today: Optional[date] = None) -> tuple[date, date]:
    """(first day, day after the last day) of a preset period ending today (UTC)."""
    days = PRESETS.get(period or DEFAULT, PRESETS[DEFAULT])
    today = today or datetime.now(timezone.utc).date()
    return today - timedelta(days=days - 1), today + timedelta(days=1)


def apply(sql: str, period: Optional[str] = None, today: Optional[date] = None) -> str:
    """`sql` with its placeholders filled for `period` (the default when None)."""
    if not uses_dates(sql):
        return sql
    start, end = window(period, today)
    values = {"from": start.isoformat(), "to": end.isoformat()}
    return _PLACEHOLDER.sub(lambda m: f"'{values[m.group(1)]}'", sql)


def default_of(layout: object) -> Optional[str]:
    """The default period saved on a dashboard's layout, or None without a filter."""
    f = layout.get(LAYOUT_KEY) if isinstance(layout, dict) else None
    if not isinstance(f, dict):
        return None
    p = f.get("default")
    return p if p in PRESETS else DEFAULT
