"""
nousviz_sdk.jobs — Async job primitives for plugin sync code.

Plugins that declare `execution_mode: async` in plugin.yaml should call
these helpers from inside their `run()` method to cooperate with the
async job worker:

    from nousviz_sdk.jobs import heartbeat, check_cancelled

    def run(self, since=None):
        for batch in self.batches():
            if check_cancelled():
                self.logger.info("cancel requested — exiting cleanly")
                return
            self.upsert_batch(batch)
            heartbeat(progress={
                "rows_done": self._total,
                "rows_expected": self._expected,
            })

For sync-mode plugins (the default `execution_mode: sync`), these
helpers are no-ops — safe to call but do nothing useful. This lets a
plugin author write `run()` against the async API and use the same
code in either mode during development.

The worker sets the current run_id via an environment variable
(NOUSVIZ_JOB_RUN_ID) before spawning the subprocess; the SDK reads it
from os.environ. For BaseSyncScript.main() invocations the run_id is
also set in a context var so Python-level helpers can find it without
env access.

Heartbeat writes are throttled to at most once per 2 seconds to prevent
plugins that call heartbeat in a tight loop from flooding the DB.

`runner_status()` (SDK 1.3.0, core v1.2.0) answers a different question:
is anything running that will pick a queued run up? A plugin with its own
"Sync" button calls it before or after it queues a run:

    from nousviz_sdk.jobs import runner_status

    status = runner_status()
    if status["worker_alive"] is False:
        message = "Queued, but background jobs are not running on the server."
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Optional

logger = logging.getLogger("nousviz_sdk.jobs")


# Context var set by BaseSyncScript.main() when it creates a job_runs row.
# Falls back to NOUSVIZ_JOB_RUN_ID env var (set by the worker for async runs
# that execute as subprocesses). None when neither is set — helpers no-op.
_current_run_id: Optional[int] = None
_last_heartbeat_at: float = 0.0
_HEARTBEAT_THROTTLE_SEC: float = 2.0


def _set_current_run_id(run_id: Optional[int]) -> None:
    """Called by BaseSyncScript.main() at run start/end. Plugin authors
    should not call this directly."""
    global _current_run_id, _last_heartbeat_at
    _current_run_id = run_id
    _last_heartbeat_at = 0.0


def get_run_id() -> Optional[int]:
    """Return the current job_runs.id, or None if not in a tracked run.

    Order of preference:
      1. Context var set by BaseSyncScript.main()
      2. NOUSVIZ_JOB_RUN_ID environment variable (set by async worker)

    Returns int or None. Plugin code that logs the run_id can use this
    without worrying about which execution mode it's in.
    """
    if _current_run_id is not None:
        return _current_run_id
    env_val = os.environ.get("NOUSVIZ_JOB_RUN_ID")
    if env_val:
        try:
            return int(env_val)
        except ValueError:
            return None
    return None


def heartbeat(progress: Optional[dict] = None) -> None:
    """Update job_runs.heartbeat_at and optionally merge `progress` into
    job_runs.progress (JSONB).

    Silent no-op when:
      - Not in a tracked run (sync-mode plugin, or standalone invocation)
      - DB is unreachable (network blip — don't fail the sync over a
        heartbeat)
      - Called more than once per 2 seconds (throttled)

    Plugin authors can call this freely in a hot loop without worrying
    about DB load.
    """
    global _last_heartbeat_at
    run_id = get_run_id()
    if run_id is None:
        return
    now = time.monotonic()
    if now - _last_heartbeat_at < _HEARTBEAT_THROTTLE_SEC:
        return
    _last_heartbeat_at = now

    try:
        from . import get_pg_conn
        with get_pg_conn() as conn:
            cur = conn.cursor()
            if progress:
                cur.execute(
                    """
                    UPDATE job_runs
                    SET heartbeat_at = now(),
                        progress = progress || %s::jsonb
                    WHERE id = %s
                    """,
                    (json.dumps(progress), run_id),
                )
            else:
                cur.execute(
                    "UPDATE job_runs SET heartbeat_at = now() WHERE id = %s",
                    (run_id,),
                )
            conn.commit()
    except Exception as e:
        logger.warning(f"heartbeat failed for run {run_id}: {e}")


def check_cancelled() -> bool:
    """Return True if the operator requested cancellation of the current run.

    Plugin code should call this between batches and exit cleanly (return
    from run()) when True. Writing partial data is OK — plugins manage
    their own transactional boundaries.

    Returns False when:
      - Not in a tracked run
      - DB is unreachable (assume not cancelled — err on the side of
        continuing work)
      - Run is in any non-cancelling state (running, paused — paused jobs
        are currently treated as not-cancelled; pause semantics are an
        operator signal, not a plugin-visible pause)
    """
    run_id = get_run_id()
    if run_id is None:
        return False

    try:
        from . import get_pg_conn
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT status FROM job_runs WHERE id = %s",
                (run_id,),
            )
            row = cur.fetchone()
            if not row:
                return False
            return row[0] == "cancelling"
    except Exception as e:
        logger.warning(f"check_cancelled failed for run {run_id}: {e}")
        return False


# ── Are background jobs running? (B350) ──────────────────────────────

# Seconds without a report before a process counts as not running. The
# same limits core uses (apps/api/src/services/background_status.py).
_SCHEDULER_ALIVE_SEC = 300
_WORKER_ALIVE_SEC = 90
_RUNNER_STATUS_TTL_SEC = 30.0

_runner_status_cache: dict = {"at": 0.0, "value": None}


def _unknown_runner_status() -> dict:
    return {
        "ok": None,
        "scheduler_alive": None,
        "worker_alive": None,
        "last_seen": {"scheduler": None, "jobs-worker": None},
        "queued": None,
        "oldest_queued_seconds": None,
    }


def runner_status(*, fresh: bool = False) -> dict:
    """Whether core's scheduler and jobs worker are running.

    A run queued while they are stopped waits until they are back, and
    nothing fails. A plugin that queues runs from its own button should
    say so, in the same way core's Sync card does. Returns:

        {
          "ok": True | False | None,
          "scheduler_alive": True | False | None,
          "worker_alive": True | False | None,
          "last_seen": {"scheduler": iso | None, "jobs-worker": iso | None},
          "queued": int | None,                 # runs waiting, all plugins
          "oldest_queued_seconds": int | None,  # None when nothing is queued
        }

    A flag is None when it is not known: the core is older than v1.2.0
    (no `process_heartbeats` table), the process has never reported, or
    the database could not be read. Treat None as "say nothing"; only
    False means "not running". `ok` is False when either flag is False.

    Never raises. The answer is cached for 30 seconds; pass `fresh=True`
    to read again.
    """
    now = time.monotonic()
    cached = _runner_status_cache["value"]
    if not fresh and cached is not None and now - _runner_status_cache["at"] < _RUNNER_STATUS_TTL_SEC:
        return dict(cached)

    result = _unknown_runner_status()
    try:
        from . import get_pg_conn
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute("SELECT to_regclass('public.process_heartbeats') IS NOT NULL")
            has_table = bool(cur.fetchone()[0])
            if has_table:
                # Several jobs-workers can run: the first writes `jobs-worker`,
                # instance n writes `jobs-worker-n`. They count as one process,
                # alive when any of them is; the freshest row stands for them all.
                cur.execute(
                    """
                    SELECT CASE WHEN process = 'scheduler' THEN 'scheduler' ELSE 'jobs-worker' END,
                           max(last_seen_at),
                           min(EXTRACT(EPOCH FROM (now() - last_seen_at)))::bigint
                    FROM process_heartbeats
                    WHERE process = 'scheduler' OR process ~ '^jobs-worker(-[0-9]+)?$'
                    GROUP BY 1
                    """
                )
                limits = {"scheduler": _SCHEDULER_ALIVE_SEC, "jobs-worker": _WORKER_ALIVE_SEC}
                flags = {"scheduler": "scheduler_alive", "jobs-worker": "worker_alive"}
                for process, last_seen_at, age in cur.fetchall():
                    result[flags[process]] = int(age) < limits[process]
                    result["last_seen"][process] = (
                        last_seen_at.isoformat() if last_seen_at is not None else None
                    )
            cur.execute(
                """
                SELECT count(*),
                       EXTRACT(EPOCH FROM (now() - min(started_at)))::bigint
                FROM job_runs WHERE status = 'queued'
                """
            )
            queued, oldest = cur.fetchone()
            result["queued"] = int(queued or 0)
            result["oldest_queued_seconds"] = int(oldest) if queued and oldest is not None else None
        known = [v for v in (result["scheduler_alive"], result["worker_alive"]) if v is not None]
        if known:
            result["ok"] = all(known)
    except Exception as e:
        logger.warning(f"runner_status unavailable: {e}")
        return _unknown_runner_status()

    _runner_status_cache["value"] = dict(result)
    _runner_status_cache["at"] = time.monotonic()
    return result
