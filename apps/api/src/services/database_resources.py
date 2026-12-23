"""
P237 — resource figures of every connected database, for /api/system/resources.

One entry per row of the `connections` table, read through the shared query
drivers (P230), so an engine added by a utility plugin appears here once its
driver has `resources()`. Core's own Postgres stays in postgres_resources.

Every database is asked at the same time and gets DEADLINE_S; one that is
slow, down or not permitted reports a plain reason and never holds up or
fails the rest. The driver's own error text is not passed on: it can name
hosts and users.
"""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import asdict
from typing import Any, Callable, Optional

from .. import query_drivers as qd

logger = logging.getLogger("nousviz.services.database_resources")

DEADLINE_S = 2.0
MAX_AT_ONCE = 8

OK, OFF, UNREACHABLE, DENIED, SLOW, UNSUPPORTED, ERROR = (
    "ok", "off", "unreachable", "denied", "timeout", "not_supported", "error")
REASONS = {
    OFF: "This connection is switched off.",
    UNREACHABLE: "The database can't be reached. Check that it is running and the connection's host and port.",
    DENIED: "The database refused the connection's user name or password.",
    SLOW: f"The database didn't answer within {DEADLINE_S:.0f} seconds.",
    UNSUPPORTED: "This type of database doesn't report resource figures yet.",
    ERROR: "The figures couldn't be read. See the API log.",
}
_DENIED_MARKS = ("access denied", "authentication failed", "password authentication", "code: 516", "code: 192", "(1045")
_SLOW_MARKS = ("timed out", "timeout", "took longer")


def _state_of(exc: BaseException) -> str:
    text = str(exc).lower()
    if isinstance(exc, qd.ResourcesNotSupported):
        return UNSUPPORTED
    if any(m in text for m in _DENIED_MARKS):
        return DENIED
    if isinstance(exc, (TimeoutError, FutureTimeout)) or any(m in text for m in _SLOW_MARKS):
        return SLOW
    if isinstance(exc, (qd.ConnectionMissing, ConnectionError, OSError)) or exc.__class__.__name__ == "OperationalError":
        return UNREACHABLE
    return ERROR


def _connections() -> list[tuple]:
    from ..db import get_pg_conn
    with get_pg_conn() as conn:
        cur = conn.cursor()
        # A `plugin:<slug>` row only holds a plugin's credentials (see
        # plugin_credentials.py); it isn't a database to look at.
        cur.execute("SELECT id::text, name, type, config, is_active FROM connections "
                    "WHERE name NOT LIKE 'plugin:%' ORDER BY type, is_default DESC, name")
        return list(cur.fetchall())


def _is_local(cfg: dict) -> bool:
    return str(cfg.get("host") or "localhost").strip().lower() in ("localhost", "127.0.0.1", "::1", "[::1]")


def get_all(load: Optional[Callable[[], list[tuple]]] = None, deadline_s: float = DEADLINE_S) -> list[dict[str, Any]]:
    """Every connection with its figures, or the reason there are none."""
    try:
        rows = (load or _connections)()
    except Exception as e:  # noqa: BLE001
        logger.warning("database_resources: connections not readable (%s)", e.__class__.__name__)
        return []

    out: list[dict[str, Any]] = []
    waiting = []
    pool = ThreadPoolExecutor(max_workers=MAX_AT_ONCE, thread_name_prefix="db-resources")
    started = time.monotonic()
    for cid, name, engine, cfg, active in rows:
        entry: dict[str, Any] = {"id": cid, "name": name, "engine": engine, "engine_label": engine, "on_this_server": True, "state": OK,
                                 "reason": None, "resources": None}
        out.append(entry)
        try:
            if isinstance(cfg, str):
                cfg = json.loads(cfg or "{}")
            cfg = cfg or {}
            entry["on_this_server"] = _is_local(cfg)
            cls = qd.DRIVERS.get(engine)
            entry["engine_label"] = (getattr(cls, "engine_label", "") or engine) if cls else engine
            if active is False:
                entry["state"] = OFF
            elif cls is None:
                entry["state"] = UNSUPPORTED
            else:
                # Stored passwords are encrypted (enc:v1:...); decrypt right
                # before connecting, as query_drivers.get_driver does.
                from ..connection_secrets import reveal_config
                waiting.append((entry, pool.submit(cls(reveal_config(cfg), label=name).resources)))
        except Exception as e:  # noqa: BLE001
            entry["state"] = _state_of(e)
    for entry, future in waiting:
        try:
            entry["resources"] = asdict(future.result(timeout=max(0.0, deadline_s - (time.monotonic() - started))))
        except Exception as e:  # noqa: BLE001
            entry["state"] = _state_of(e)
            if entry["state"] == ERROR:
                logger.warning("database_resources: %s connection %s failed (%s)", entry["engine"], entry["id"], e.__class__.__name__)
    # Not waited for: a database that hangs ends on its own socket timeout.
    pool.shutdown(wait=False, cancel_futures=True)
    for entry in out:
        entry["reason"] = REASONS.get(entry["state"])
    return out
