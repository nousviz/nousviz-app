"""Daily cleanup of the AI tables (run by the retention worker, 04:00 UTC).

Unlike the retention policies, which ship paused for the operator to turn
on, this always runs: these rows have no use after the times below, and
the token table would otherwise gain about 48 rows a day per connected app.

* access tokens: a day after they expired (they last an hour);
* refresh tokens: 90 days after they were replaced or revoked. They are
  kept that long so a copied one used again still ends its connection;
* sign-in codes, and registered apps never used for 30 days (oauth.cleanup);
* chart links: after 90 days;
* limit counters: windows over 2 days old, running-query rows over an hour.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("nousviz.ai.housekeeping")

STEPS: list[tuple[str, str]] = [
    ("access_tokens", "DELETE FROM ai_oauth_tokens WHERE kind = 'access' AND expires_at < now() - interval '1 day'"),
    ("refresh_tokens", "DELETE FROM ai_oauth_tokens WHERE kind = 'refresh' AND revoked_at < now() - interval '90 days'"),
    ("charts", "DELETE FROM ai_charts WHERE created_at < now() - interval '90 days'"),
    ("rate_counts", "DELETE FROM ai_rate_counts WHERE window_start < now() - interval '2 days'"),
    ("running_queries", "DELETE FROM ai_running_queries WHERE started_at < now() - interval '1 hour'"),
]


def cleanup() -> dict[str, int | str]:
    """Run every step in its own transaction; {step: rows deleted or error}."""
    from ..db import get_pg_conn
    from .oauth import cleanup as oauth_cleanup
    out: dict[str, int | str] = {}
    for name, sql in STEPS:
        try:
            with get_pg_conn() as conn:
                cur = conn.cursor()
                cur.execute(sql)
                out[name] = cur.rowcount
        except Exception as e:  # noqa: BLE001 — e.g. a migration not applied yet
            out[name] = f"error: {e.__class__.__name__}"
            logger.warning("ai housekeeping: %s failed", name, exc_info=True)
    try:
        with get_pg_conn() as conn:
            oauth_cleanup(conn.cursor())
        out["codes_and_unused_apps"] = "done"
    except Exception as e:  # noqa: BLE001
        out["codes_and_unused_apps"] = f"error: {e.__class__.__name__}"
    return out
