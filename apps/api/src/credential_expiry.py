"""When API keys and AI connections stop working.

* An API key may have its own ``expires_at``, chosen when it is made.
* ``NOUSVIZ_API_KEY_MAX_DAYS`` caps every key at that many days from its
  creation, keys made before the setting included.
* ``NOUSVIZ_AI_CONNECTION_MAX_DAYS`` caps AI connections (OAuth grants) at
  that many days from their approval; the app then has to be connected
  again. Access tokens already last an hour.

Both settings are off (unset) by default. The SQL fragments below are used
wherever a key or connection is checked, so the rule is the same
everywhere; each takes the cap twice as parameters.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

KEY_CHOICES = (30, 90, 365)        # days offered when a key is made; or never
WARN_DAYS = 7                      # "expires soon" in the web app


def _days(name: str) -> Optional[int]:
    try:
        value = int(os.environ.get(name, "") or 0)
    except ValueError:
        return None
    return value if value > 0 else None


def api_key_max_days() -> Optional[int]:
    return _days("NOUSVIZ_API_KEY_MAX_DAYS")


def ai_connection_max_days() -> Optional[int]:
    return _days("NOUSVIZ_AI_CONNECTION_MAX_DAYS")


def key_alive(alias: str = "k") -> str:
    """SQL: the key hasn't expired, by its own date or by the cap."""
    return (f"({alias}.expires_at IS NULL OR {alias}.expires_at > now()) "
            f"AND (%s::int IS NULL OR {alias}.created_at > now() - make_interval(days => %s::int))")


def connection_alive(alias: str = "g") -> str:
    """SQL: the AI connection is younger than the cap."""
    return f"(%s::int IS NULL OR {alias}.created_at > now() - make_interval(days => %s::int))"


def key_expires_at(chosen_days: Optional[int], now: Optional[datetime] = None) -> Optional[datetime]:
    """The expiry stored for a new key: what was chosen, within the cap."""
    now = now or datetime.now(timezone.utc)
    cap = api_key_max_days()
    days = min(d for d in (chosen_days, cap) if d) if (chosen_days or cap) else None
    return now + timedelta(days=days) if days else None


def effective(expires_at: Optional[datetime], created_at: Optional[datetime],
              cap: Optional[int]) -> Optional[datetime]:
    """The earlier of a stored expiry and the cap, for display."""
    capped = created_at + timedelta(days=cap) if cap and created_at else None
    dates = [d for d in (expires_at, capped) if d]
    return min(dates) if dates else None
