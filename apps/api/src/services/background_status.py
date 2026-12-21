"""
B350 (v1.2.0) — are the background processes running?

Syncs and alerts are run by three processes outside the API: the
scheduler (queues runs on cron), the jobs worker (runs them) and the
alert runner (hourly). Before B350 core only knew that the scheduler was
alive, and showed it in one place. When a server restart did not bring
the processes back, the app stayed online and nothing said that no job
was running.

Two halves:

  beat(process)          called by each process; one single-row upsert
                         into process_heartbeats.
  background_status()    called by the API; reads those rows and the
                         queue, applies the thresholds, and caches the
                         answer for 30 seconds.

Cost: three rows that never grow, one write per process every 30 seconds
(hourly for the alert runner), and at most two reads a minute per API
worker however many people are signed in.
"""
from __future__ import annotations

import logging
import os
import re
import socket
import threading
import time
from datetime import datetime, timezone
from typing import Any, Optional

from ..db import get_pg_conn

logger = logging.getLogger("nousviz.services.background_status")

SCHEDULER = "scheduler"
JOBS_WORKER = "jobs-worker"
ALERTS = "alerts"

# Seconds without a heartbeat before a process counts as not running.
#   scheduler    polls every 30-35 s; 5 minutes is the limit core has used
#                for `scheduler_alive` since v0.9.3.
#   jobs-worker  beats every 30 s; 90 s matches WORKER_ALIVE_THRESHOLD_SEC
#                in job_dashboard.py.
#   alerts       runs once an hour; 2 hours allows one missed run.
ALIVE_THRESHOLD_SEC: dict[str, int] = {
    SCHEDULER: 300,
    JOBS_WORKER: 90,
    ALERTS: 7200,
}

# Several jobs-workers can run (NOUSVIZ_JOBS_WORKERS, PM2 instances). The
# first writes the `jobs-worker` row, instance n writes `jobs-worker-n`
# (apps/worker/src/run_jobs.py, _heartbeat_name). Together they are one
# process here: alive when any of them reported within the threshold.
_WORKER_ROW = re.compile(rf"^{re.escape(JOBS_WORKER)}(?:-\d+)?$")

# The processes whose absence means "nothing is syncing". The alert runner
# is reported but does not decide `ok`: an install may run no alerts.
REQUIRED = (SCHEDULER, JOBS_WORKER)

# The jobs worker polls every 2 seconds; it must not write that often.
BEAT_INTERVAL_SEC = 30.0

CACHE_TTL_SEC = 30.0

_UPSERT_SQL = """
    INSERT INTO process_heartbeats (process, instance, started_at, last_seen_at)
    VALUES (%s, %s, now(), now())
    ON CONFLICT (process) DO UPDATE SET
        started_at = CASE
            WHEN process_heartbeats.instance = EXCLUDED.instance
            THEN process_heartbeats.started_at
            ELSE now()
        END,
        instance = EXCLUDED.instance,
        last_seen_at = now()
"""


def instance_id() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


# ── Writers ──────────────────────────────────────────────────────────

_last_beat_at: dict[str, float] = {}


def beat(process: str, *, min_interval_sec: float = 0.0, conn: Any = None) -> bool:
    """Record that `process` is alive. Returns True when a row was written.

    `min_interval_sec` skips the write when the last one from this process
    was more recent, so a caller in a tight loop stays cheap.

    A failed write is logged and swallowed: a process must never stop
    because it could not say that it is running. This includes a database
    that does not have the table yet (code updated before the migration).
    """
    now = time.monotonic()
    last = _last_beat_at.get(process)
    if min_interval_sec > 0 and last is not None and now - last < min_interval_sec:
        return False
    # Set before the write, so a database that is down is not retried on
    # every 2-second poll.
    _last_beat_at[process] = now
    try:
        if conn is not None:
            cur = conn.cursor()
            cur.execute(_UPSERT_SQL, (process, instance_id()))
            conn.commit()
        else:
            with get_pg_conn() as pooled:
                cur = pooled.cursor()
                cur.execute(_UPSERT_SQL, (process, instance_id()))
        return True
    except Exception as exc:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        logger.warning("heartbeat write failed for %s: %s", process, exc)
        return False


# ── Reader ───────────────────────────────────────────────────────────

_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "value": None}


def invalidate_cache() -> None:
    with _cache_lock:
        _cache["at"] = 0.0
        _cache["value"] = None


def _iso(ts: Optional[datetime]) -> Optional[str]:
    return ts.isoformat() if ts is not None else None


def _read() -> dict:
    """One connection, two or three statements. Raises on a database error."""
    rows: dict[str, tuple] = {}
    table_present = True
    registry_age: Optional[int] = None
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT to_regclass('public.process_heartbeats') IS NOT NULL")
        table_present = bool(cur.fetchone()[0])
        if table_present:
            cur.execute(
                """
                SELECT process, instance, started_at, last_seen_at,
                       EXTRACT(EPOCH FROM (now() - last_seen_at))::bigint
                FROM process_heartbeats
                """
            )
            for process, instance, started_at, last_seen_at, age in cur.fetchall():
                rows[process] = (instance, started_at, last_seen_at, int(age))
        if SCHEDULER not in rows:
            # A scheduler from before v1.2.0 writes no heartbeat but still
            # touches its registry rows on every poll.
            cur.execute(
                "SELECT EXTRACT(EPOCH FROM (now() - max(updated_at)))::bigint "
                "FROM sync_schedule_registry"
            )
            r = cur.fetchone()
            registry_age = int(r[0]) if r and r[0] is not None else None
        cur.execute(
            """
            SELECT count(*),
                   COALESCE(EXTRACT(EPOCH FROM (now() - min(started_at)))::bigint, 0)
            FROM job_runs WHERE status = 'queued'
            """
        )
        queued, oldest = cur.fetchone()

    # Every jobs-worker instance's row; the one heard from most recently
    # stands for them all, and the count says how many are running.
    worker_rows = [r for name, r in rows.items() if _WORKER_ROW.match(name)]
    if worker_rows:
        rows[JOBS_WORKER] = min(worker_rows, key=lambda r: r[3])
    workers_running = sum(1 for r in worker_rows if r[3] < ALIVE_THRESHOLD_SEC[JOBS_WORKER])

    processes = []
    for name in (SCHEDULER, JOBS_WORKER, ALERTS):
        row = rows.get(name)
        limit = ALIVE_THRESHOLD_SEC[name]
        if row is None:
            alive = (
                name == SCHEDULER
                and registry_age is not None
                and registry_age < limit
            )
            processes.append({
                "process": name, "alive": alive, "reported": False,
                "last_seen_at": None, "age_seconds": None,
                "started_at": None, "instance": None,
                "threshold_seconds": limit,
            })
            continue
        instance, started_at, last_seen_at, age = row
        processes.append({
            "process": name,
            "alive": age < limit,
            "reported": True,
            "last_seen_at": _iso(last_seen_at),
            "age_seconds": age,
            "started_at": _iso(started_at),
            "instance": instance,
            "threshold_seconds": limit,
        })

    by_name = {p["process"]: p for p in processes}
    # Down: reported once, then stopped. That is the case a restart
    # leaves behind, and the one that raises the warning.
    down = [n for n in REQUIRED if by_name[n]["reported"] and not by_name[n]["alive"]]
    # Never reported: the process still runs code from before v1.2.0 (the
    # API was updated and it was not restarted), or it has never run on
    # this install. Not an alarm; a restart of the process settles it.
    not_reporting = [
        n for n in REQUIRED if not by_name[n]["reported"] and not by_name[n]["alive"]
    ]
    stopped_at: Optional[str] = None
    stopped_for: Optional[int] = None
    if down:
        longest = max((by_name[n] for n in down), key=lambda p: p["age_seconds"])
        stopped_at = longest["last_seen_at"]
        stopped_for = longest["age_seconds"]

    # The alert runner does not decide `ok` (syncing does not depend on
    # it), but when it reported once and then stopped, no alert is sent.
    alerts = by_name[ALERTS]
    alerts_down = bool(alerts["reported"] and not alerts["alive"])

    return {
        "ok": not down,
        "known": table_present,
        "scheduler_alive": by_name[SCHEDULER]["alive"],
        "worker_alive": by_name[JOBS_WORKER]["alive"],
        "alerts_alive": by_name[ALERTS]["alive"],
        "alerts_down": alerts_down,
        "alerts_stopped_at": alerts["last_seen_at"] if alerts_down else None,
        "alerts_stopped_for_seconds": alerts["age_seconds"] if alerts_down else None,
        "down": down,
        "not_reporting": not_reporting,
        "stopped_at": stopped_at,
        "stopped_for_seconds": stopped_for,
        "workers_running": workers_running,
        "queued": int(queued or 0),
        "oldest_queued_seconds": int(oldest or 0) if queued else None,
        "processes": processes,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def background_status(*, fresh: bool = False) -> dict:
    """Status of the background processes, cached for CACHE_TTL_SEC.

    `known` is False when this database has no process_heartbeats table
    (code updated, migration not yet applied). Callers then treat the
    state as unknown and show no warning.

    `ok` is False only for a required process that reported once and then
    stopped. One that has never reported is listed in `not_reporting`
    and raises no warning: after an update the API can be newer than a
    scheduler or worker that was not restarted.

    Raises when the database cannot be read; callers decide what that
    means for them.
    """
    now = time.monotonic()
    with _cache_lock:
        cached = _cache["value"]
        if not fresh and cached is not None and now - _cache["at"] < CACHE_TTL_SEC:
            return cached
    value = _read()
    with _cache_lock:
        _cache["value"] = value
        _cache["at"] = time.monotonic()
    return value


def worker_alive_or_none() -> Optional[bool]:
    """True/False when known, None when it cannot be determined. For
    callers that add a warning and must never fail because of it."""
    try:
        status = background_status()
    except Exception as exc:
        logger.warning("background status unavailable: %s", exc)
        return None
    if not status["known"] or JOBS_WORKER in status["not_reporting"]:
        return None
    return bool(status["worker_alive"])


# ── Will the processes come back after a restart? ────────────────────

PM2_BOOT_CACHE_TTL_SEC = 600.0
_pm2_boot_cache: dict[str, Any] = {"at": 0.0, "value": None, "set": False}


def _under_pm2() -> bool:
    """pm2 sets `pm_id` in the environment of every process it starts."""
    return "pm_id" in os.environ


def pm2_boot_unit() -> str:
    """The systemd unit `pm2 startup` installs for the current user."""
    import getpass
    return f"pm2-{getpass.getuser()}"


def pm2_boot_enabled(*, fresh: bool = False) -> Optional[bool]:
    """True when pm2 is set to start at boot, False when it is not, None
    when the question does not apply or cannot be answered (the API is
    not run by pm2, or this is not a systemd machine).

    `pm2 save` stores the process list, but pm2 itself only starts at
    boot after `pm2 startup` has installed a systemd unit. Without it a
    server restart leaves every background process stopped (B350).

    Cached for 10 minutes: it runs `systemctl is-enabled`.
    """
    now = time.monotonic()
    if (
        not fresh
        and _pm2_boot_cache["set"]
        and now - _pm2_boot_cache["at"] < PM2_BOOT_CACHE_TTL_SEC
    ):
        return _pm2_boot_cache["value"]

    value: Optional[bool] = None
    if _under_pm2():
        import shutil
        import subprocess
        systemctl = shutil.which("systemctl")
        if systemctl:
            try:
                proc = subprocess.run(
                    [systemctl, "is-enabled", pm2_boot_unit()],
                    capture_output=True, text=True, timeout=5,
                )
                answer = (proc.stdout or "").strip().splitlines()[:1]
                state = answer[0] if answer else ""
                if state in ("enabled", "enabled-runtime", "static", "alias"):
                    value = True
                elif state in ("disabled", "masked", "not-found", "") and proc.returncode != 0:
                    value = False
            except Exception as exc:
                logger.warning("pm2 boot check failed: %s", exc)
                value = None

    _pm2_boot_cache.update({"at": now, "value": value, "set": True})
    return value


# No commands here: the caller may be a user who cannot reach the server.
# The app adds the steps for administrators.
NOT_RUNNING_WARNING = (
    "The run is queued, but background jobs are not running, so it will not "
    "start until they are back. It will start by itself then."
)
