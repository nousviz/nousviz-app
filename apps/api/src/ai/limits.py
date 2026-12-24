"""Limits on AI apps, shared by every API worker and server.

* ``over_limit(key, limit, window_s)``: calls per key and time window
  (tool calls per connected app, app registrations per address). Counted
  in Postgres (``ai_rate_counts``), so 4 workers allow 60 calls a minute,
  not 4 × 60.
* ``query_slot(user_id)``: at most a few AI queries running at once per
  person (``ai_running_queries``). Each query holds a database connection
  for up to 30 seconds; without this, one person's apps could hold them all.
* ``Failures``: failed sign-ins per address, in this process's memory. It
  is checked before any database work, so a flood of bad tokens costs no
  queries; nginx limits requests per address too.

If migration 090 hasn't run, the shared counts fall back to this process's
memory, as before.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from typing import Iterator, Optional

logger = logging.getLogger("nousviz.ai.limits")

RUNNING_STALE_S = 60       # a running-query row older than this no longer counts


def concurrent_queries() -> int:
    try:
        return max(1, int(os.environ.get("NOUSVIZ_MCP_CONCURRENT_QUERIES", "3")))
    except ValueError:
        return 3


class LimitReached(Exception):
    """A limit was reached; the message says what to do."""


# ── Calls per window ─────────────────────────────────────────────────────

_local_lock = threading.Lock()
_local_counts: "OrderedDict[tuple[str, int], int]" = OrderedDict()
_LOCAL_MAX_KEYS = 20_000


def _local_over(key: str, limit: int, window_s: int) -> bool:
    window = int(time.time() // window_s)
    with _local_lock:
        n = _local_counts.get((key, window), 0) + 1
        _local_counts[(key, window)] = n
        _local_counts.move_to_end((key, window))
        while len(_local_counts) > _LOCAL_MAX_KEYS:
            _local_counts.popitem(last=False)
    return n > limit


def over_limit(key: str, limit: int, window_s: int) -> bool:
    """Count one call for `key`; True when this call is over `limit` in the
    current `window_s` window."""
    from ..db import get_pg_conn
    try:
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO ai_rate_counts (key, window_start, n)
                VALUES (%s, to_timestamp(floor(extract(epoch FROM now()) / %s) * %s), 1)
                ON CONFLICT (key, window_start) DO UPDATE SET n = ai_rate_counts.n + 1
                RETURNING n
                """,
                (key, int(window_s), int(window_s)),
            )
            return cur.fetchone()[0] > limit
    except Exception as e:  # noqa: BLE001 — migration 090 not applied, or the database is busy
        logger.debug("ai limits: shared count unavailable (%s)", e.__class__.__name__)
        return _local_over(key, limit, window_s)


# ── Queries running at once ──────────────────────────────────────────────

_local_running: dict[str, int] = {}


@contextmanager
def query_slot(user_id: str, max_running: Optional[int] = None) -> Iterator[None]:
    """Hold one of the person's AI query slots while the query runs."""
    from ..db import get_pg_conn
    limit = max_running or concurrent_queries()
    uid = str(user_id or "")
    slot: Optional[str] = None
    local = False
    try:
        with get_pg_conn() as conn:
            cur = conn.cursor()
            # One person's slot checks run one at a time, so two can't both
            # see a free slot. The lock ends with this transaction.
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("ai-queries:" + uid,))
            cur.execute("SELECT count(*) FROM ai_running_queries WHERE user_id = %s "
                        "AND started_at > now() - %s * interval '1 second'", (uid, RUNNING_STALE_S))
            if cur.fetchone()[0] >= limit:
                raise LimitReached(_busy(limit))
            cur.execute("INSERT INTO ai_running_queries (user_id) VALUES (%s) RETURNING id::text", (uid,))
            slot = cur.fetchone()[0]
    except LimitReached:
        raise
    except Exception as e:  # noqa: BLE001 — migration 090 not applied: count in this process
        logger.debug("ai limits: shared slots unavailable (%s)", e.__class__.__name__)
        with _local_lock:
            if _local_running.get(uid, 0) >= limit:
                raise LimitReached(_busy(limit)) from None
            _local_running[uid] = _local_running.get(uid, 0) + 1
        local = True
    try:
        yield
    finally:
        if local:
            with _local_lock:
                _local_running[uid] = max(0, _local_running.get(uid, 1) - 1)
        elif slot:
            try:
                with get_pg_conn() as conn:
                    conn.cursor().execute("DELETE FROM ai_running_queries WHERE id = %s::uuid", (slot,))
            except Exception:  # noqa: BLE001 — the row stops counting after RUNNING_STALE_S
                logger.warning("ai limits: running-query row not removed", exc_info=True)


def _busy(limit: int) -> str:
    return (f"This person already has {limit} AI queries running. Wait for one to finish, "
            "and aggregate in SQL so queries stay quick.")


# ── Failed sign-ins per address (this process) ───────────────────────────

class Failures:
    """Failures per key within a window, bounded in memory."""

    def __init__(self, max_failures: int, window_s: int, max_keys: int = 10_000):
        self.max_failures, self.window_s, self.max_keys = max_failures, window_s, max_keys
        self._seen: "OrderedDict[str, list[float]]" = OrderedDict()
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        return [t for t in self._seen.get(key, []) if now - t < self.window_s]

    def blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key, time.time())) >= self.max_failures

    def record(self, key: str) -> None:
        now = time.time()
        with self._lock:
            self._seen[key] = self._recent(key, now) + [now]
            self._seen.move_to_end(key)
            while len(self._seen) > self.max_keys:
                self._seen.popitem(last=False)


def client_ip(request) -> str:
    """The caller's address. Behind a proxy on this machine (nginx), the
    address nginx saw: X-Real-IP, or the last X-Forwarded-For entry, which
    nginx appends. The first entry is whatever the client sent, so it is
    never trusted."""
    peer = request.client.host if getattr(request, "client", None) else ""
    try:
        behind_proxy = ipaddress.ip_address(peer).is_loopback
    except ValueError:
        behind_proxy = False
    if behind_proxy:
        real = (request.headers.get("x-real-ip") or "").strip()
        if real:
            return real
        forwarded = [p.strip() for p in (request.headers.get("x-forwarded-for") or "").split(",") if p.strip()]
        if forwarded:
            return forwarded[-1]
    return peer or "unknown"
