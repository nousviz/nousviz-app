"""B350 (v1.2.0): say so when background jobs are not running.

Covers the status service (thresholds, a process that never reported,
the cache, the worker's 30-second write limit), the two health routes
(the public one returns nothing but `ok`), the sync response warning,
the Jobs dashboard flag and `nousviz_sdk.jobs.runner_status()`.

No database: every read and write goes through a fake connection.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sdk"))

from apps.api.src.services import background_status as bg  # noqa: E402

NOW = datetime(2026, 11, 30, 12, 0, 0, tzinfo=timezone.utc)


# ── A fake Postgres ──────────────────────────────────────────────────


class _Cursor:
    """Answers the statements the service and the SDK send, from a small
    description of the database."""

    def __init__(self, db):
        self.db = db
        self._rows: list[tuple] = []

    def execute(self, sql, params=None):
        db = self.db
        db["statements"].append((" ".join(str(sql).split()), params))
        text = str(sql)
        if "to_regclass" in text:
            self._rows = [(db["has_table"],)]
        elif "INSERT INTO process_heartbeats" in text:
            if db.get("write_fails"):
                raise RuntimeError("relation \"process_heartbeats\" does not exist")
            db["writes"].append(params)
            self._rows = []
        elif "FROM process_heartbeats" in text:
            rows = [
                (name, f"host:{i}", NOW - timedelta(days=1), NOW - timedelta(seconds=age), age)
                for i, (name, age) in enumerate(db["beats"].items())
            ]
            if "GROUP BY" in text:
                # The SDK: the scheduler, and every jobs-worker instance as one
                # process (its freshest row), three columns.
                assert "process ~ '^jobs-worker(-[0-9]+)?$'" in text
                grouped: dict[str, tuple] = {}
                for name, _inst, _start, seen, age in rows:
                    if name == "scheduler":
                        key = "scheduler"
                    elif re.match(r"^jobs-worker(-[0-9]+)?$", name):
                        key = "jobs-worker"
                    else:
                        continue
                    if key not in grouped or age < grouped[key][2]:
                        grouped[key] = (key, seen, age)
                self._rows = list(grouped.values())
            else:
                self._rows = rows
        elif "FROM sync_schedule_registry" in text:
            self._rows = [(db.get("registry_age"),)]
        elif "FROM job_runs WHERE status = 'queued'" in text:
            self._rows = [(db["queued"], db["oldest"] if db["queued"] else None)]
        else:
            raise AssertionError(f"unexpected statement: {text}")

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _Conn:
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return _Cursor(self.db)

    def commit(self):
        self.db["commits"] += 1

    def rollback(self):
        self.db["rollbacks"] += 1

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


def _db(**over):
    db = {
        "has_table": True,
        "beats": {"scheduler": 10, "jobs-worker": 10, "alerts": 600},
        "registry_age": None,
        "queued": 0,
        "oldest": 0,
        "statements": [], "writes": [], "commits": 0, "rollbacks": 0,
    }
    db.update(over)
    return db


@pytest.fixture
def use_db(monkeypatch):
    """Point the status service at a fake database and clear its caches."""
    def _use(**over):
        db = _db(**over)
        monkeypatch.setattr(bg, "get_pg_conn", lambda: _Conn(db))
        bg.invalidate_cache()
        bg._last_beat_at.clear()
        return db
    yield _use
    bg.invalidate_cache()
    bg._last_beat_at.clear()


def _by_name(status):
    return {p["process"]: p for p in status["processes"]}


# ── Thresholds ───────────────────────────────────────────────────────


def test_everything_running(use_db):
    use_db()
    s = bg.background_status()
    assert s["ok"] is True and s["known"] is True
    assert s["scheduler_alive"] and s["worker_alive"] and s["alerts_alive"]
    assert s["down"] == [] and s["not_reporting"] == []
    assert s["stopped_at"] is None and s["stopped_for_seconds"] is None


@pytest.mark.parametrize("process, age, alive", [
    ("scheduler", 299, True), ("scheduler", 300, False),
    ("jobs-worker", 89, True), ("jobs-worker", 90, False),
    ("alerts", 7199, True), ("alerts", 7200, False),
])
def test_each_process_has_its_own_limit(use_db, process, age, alive):
    beats = {"scheduler": 10, "jobs-worker": 10, "alerts": 600}
    beats[process] = age
    use_db(beats=beats)
    assert _by_name(bg.background_status())[process]["alive"] is alive


# ── Several jobs-workers (NOUSVIZ_JOBS_WORKERS) ──────────────────────


def test_two_running_workers_are_counted(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker": 5, "jobs-worker-1": 20, "alerts": 600})
    s = bg.background_status()
    assert s["ok"] is True and s["worker_alive"] is True and s["workers_running"] == 2
    assert [p["process"] for p in s["processes"]] == ["scheduler", "jobs-worker", "alerts"]
    assert _by_name(s)["jobs-worker"]["age_seconds"] == 5


def test_the_first_worker_stopping_is_not_an_outage_while_another_runs(use_db):
    """The false alarm this guards: only `jobs-worker` was read, so a stopped
    first instance said "nothing is syncing" while the second ran jobs."""
    use_db(beats={"scheduler": 10, "jobs-worker": 4000, "jobs-worker-1": 15, "alerts": 600})
    s = bg.background_status()
    assert s["ok"] is True and s["worker_alive"] is True and s["down"] == []
    assert s["workers_running"] == 1
    assert _by_name(s)["jobs-worker"]["age_seconds"] == 15        # the freshest stands for them all


def test_a_stopped_second_worker_shows_in_the_count(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker": 10, "jobs-worker-1": 4000, "alerts": 600})
    s = bg.background_status()
    assert s["ok"] is True and s["workers_running"] == 1


def test_every_worker_stopped_is_an_outage_since_the_last_one(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker": 9000, "jobs-worker-1": 4000, "alerts": 600})
    s = bg.background_status()
    assert s["ok"] is False and s["down"] == ["jobs-worker"] and s["workers_running"] == 0
    assert s["stopped_for_seconds"] == 4000


def test_only_worker_rows_count_as_workers(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker-x": 1, "jobs-workers": 1, "my-jobs-worker-1": 1, "alerts": 600})
    s = bg.background_status()
    assert s["workers_running"] == 0 and s["worker_alive"] is False
    assert "jobs-worker" in s["not_reporting"]


def test_the_jobs_dashboard_reports_the_worker_count(monkeypatch):
    from apps.api.src.services import job_dashboard
    monkeypatch.setattr(bg, "background_status", lambda **_k: {"known": True, "workers_running": 2})
    assert job_dashboard._workers_running() == 2
    monkeypatch.setattr(bg, "background_status", lambda **_k: {"known": False, "workers_running": 0})
    assert job_dashboard._workers_running() is None


def test_the_limits_are_the_ones_the_ticket_names():
    from apps.api.src.services.job_dashboard import WORKER_ALIVE_THRESHOLD_SEC
    assert bg.ALIVE_THRESHOLD_SEC == {"scheduler": 300, "jobs-worker": 90, "alerts": 7200}
    assert bg.ALIVE_THRESHOLD_SEC["jobs-worker"] == WORKER_ALIVE_THRESHOLD_SEC


def test_the_outage_this_ticket_came_from(use_db):
    """Restart on a Friday; three days later the rows are stale."""
    three_days = 3 * 86400 + 7 * 3600
    use_db(beats={"scheduler": three_days, "jobs-worker": three_days + 20, "alerts": three_days},
           queued=2, oldest=1800)
    s = bg.background_status()
    assert s["ok"] is False
    assert s["down"] == ["scheduler", "jobs-worker"]
    assert s["stopped_for_seconds"] == three_days + 20      # the longer of the two
    assert s["stopped_at"] is not None
    assert s["queued"] == 2 and s["oldest_queued_seconds"] == 1800


def test_the_alert_runner_does_not_decide_ok(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker": 10, "alerts": 90000})
    s = bg.background_status()
    assert s["alerts_alive"] is False
    assert s["ok"] is True and s["down"] == []
    # ... but it is reported, so the app can say that no alert is sent.
    assert s["alerts_down"] is True
    assert s["alerts_stopped_for_seconds"] == 90000 and s["alerts_stopped_at"] is not None


def test_an_alert_runner_that_never_ran_is_not_reported_as_stopped(use_db):
    use_db(beats={"scheduler": 10, "jobs-worker": 10})
    s = bg.background_status()
    assert s["alerts_alive"] is False and s["alerts_down"] is False
    assert s["alerts_stopped_at"] is None and s["alerts_stopped_for_seconds"] is None


def test_a_running_alert_runner_is_not_down(use_db):
    use_db()
    s = bg.background_status()
    assert s["alerts_alive"] is True and s["alerts_down"] is False


def test_nothing_queued_has_no_oldest(use_db):
    use_db(queued=0, oldest=0)
    assert bg.background_status()["oldest_queued_seconds"] is None


# ── A process that has never reported ────────────────────────────────


def test_a_process_with_no_row_is_not_alive_and_not_an_alarm(use_db):
    """After an update the API can be newer than a worker that was not
    restarted. That is not "stopped": no warning, and `ok` stays true."""
    use_db(beats={"scheduler": 10})
    s = bg.background_status()
    worker = _by_name(s)["jobs-worker"]
    assert worker["alive"] is False and worker["reported"] is False
    assert worker["last_seen_at"] is None
    assert s["not_reporting"] == ["jobs-worker"]
    assert s["down"] == [] and s["ok"] is True
    assert bg.worker_alive_or_none() is None


def test_a_scheduler_from_before_this_version_is_read_from_the_registry(use_db):
    use_db(beats={"jobs-worker": 10}, registry_age=20)
    s = bg.background_status()
    assert s["scheduler_alive"] is True
    assert _by_name(s)["scheduler"]["reported"] is False
    assert s["not_reporting"] == []


def test_a_scheduler_with_no_row_and_a_stale_registry_is_not_reporting(use_db):
    use_db(beats={"jobs-worker": 10}, registry_age=5000)
    s = bg.background_status()
    assert s["scheduler_alive"] is False
    assert s["not_reporting"] == ["scheduler"] and s["ok"] is True


def test_a_database_without_the_table_is_unknown(use_db):
    db = use_db(has_table=False, beats={})
    s = bg.background_status()
    assert s["known"] is False
    assert bg.worker_alive_or_none() is None
    assert not any("FROM process_heartbeats" in sql for sql, _ in db["statements"])


# ── Cache ────────────────────────────────────────────────────────────


def test_the_answer_is_cached_for_30_seconds(use_db, monkeypatch):
    db = use_db()
    clock = {"t": 1000.0}
    monkeypatch.setattr(bg.time, "monotonic", lambda: clock["t"])
    bg.background_status()
    reads = len(db["statements"])
    clock["t"] += 29
    bg.background_status()
    assert len(db["statements"]) == reads            # served from the cache
    clock["t"] += 2
    bg.background_status()
    assert len(db["statements"]) > reads             # read again after 30 s
    assert bg.CACHE_TTL_SEC == 30.0


def test_fresh_skips_the_cache(use_db):
    db = use_db()
    bg.background_status()
    reads = len(db["statements"])
    bg.background_status(fresh=True)
    assert len(db["statements"]) > reads


def test_worker_alive_or_none_never_raises(monkeypatch):
    def boom():
        raise RuntimeError("database is down")
    monkeypatch.setattr(bg, "get_pg_conn", boom)
    bg.invalidate_cache()
    assert bg.worker_alive_or_none() is None


# ── Writers ──────────────────────────────────────────────────────────


def test_beat_writes_one_row_for_the_process(use_db):
    db = use_db()
    assert bg.beat(bg.SCHEDULER) is True
    assert db["writes"] == [("scheduler", bg.instance_id())]
    sql = db["statements"][-1][0]
    assert "ON CONFLICT (process) DO UPDATE" in sql          # one row per process, for ever


def test_the_worker_writes_at_most_once_every_30_seconds(use_db, monkeypatch):
    """The worker polls every 2 seconds. An hour of idle polling writes
    120 rows-worth of updates, not 1,800."""
    db = use_db()
    clock = {"t": 5000.0}
    monkeypatch.setattr(bg.time, "monotonic", lambda: clock["t"])
    for _ in range(1800):                                     # one hour of 2-second polls
        bg.beat(bg.JOBS_WORKER, min_interval_sec=bg.BEAT_INTERVAL_SEC)
        clock["t"] += 2.0
    assert len(db["writes"]) == 120
    assert bg.BEAT_INTERVAL_SEC == 30.0
    assert bg.BEAT_INTERVAL_SEC < bg.ALIVE_THRESHOLD_SEC["jobs-worker"]


def test_a_failed_write_never_stops_the_process(use_db, monkeypatch):
    db = use_db(write_fails=True)
    clock = {"t": 100.0}
    monkeypatch.setattr(bg.time, "monotonic", lambda: clock["t"])
    assert bg.beat(bg.JOBS_WORKER, min_interval_sec=30.0) is False
    # ... and a database that is down is not retried on every poll.
    clock["t"] += 2
    statements = len(db["statements"])
    assert bg.beat(bg.JOBS_WORKER, min_interval_sec=30.0) is False
    assert len(db["statements"]) == statements


def test_beat_on_a_connection_the_caller_owns(use_db):
    """The alert runner has its own connection, not the pool."""
    db = use_db()
    conn = _Conn(db)
    assert bg.beat(bg.ALERTS, conn=conn) is True
    assert db["writes"] == [("alerts", bg.instance_id())] and db["commits"] == 1
    db["write_fails"] = True
    assert bg.beat(bg.ALERTS, conn=conn) is False
    assert db["rollbacks"] == 1                               # the connection stays usable


def test_each_process_calls_beat():
    """The three writers are wired in (source check; the loops need a
    database to run)."""
    worker = (REPO_ROOT / "apps/worker/src/run_jobs.py").read_text()
    scheduler = (REPO_ROOT / "apps/worker/src/run_scheduler.py").read_text()
    alerts = (REPO_ROOT / "apps/worker/src/run_alerts.py").read_text()
    assert "_background.beat(_background.SCHEDULER)" in scheduler
    assert "_background.beat(_background.ALERTS, conn=pg)" in alerts
    assert "min_interval_sec=_background.BEAT_INTERVAL_SEC" in worker
    # idle loop, the loop that waits on a sync, and around a hook
    assert worker.count("_beat_process()") >= 4
    assert "with _beating():" in worker


# ── Routes ───────────────────────────────────────────────────────────


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def _request(headers=None):
    return SimpleNamespace(headers=headers or {}, url=SimpleNamespace(path="/api/health/background"),
                           method="GET", state=SimpleNamespace(), cookies={})


def test_the_public_route_returns_nothing_but_ok(use_db):
    from apps.api.src.routes import health
    use_db()
    assert _run(health.background_ok()) == {"ok": True}

    three_days = 3 * 86400
    use_db(beats={"scheduler": three_days, "jobs-worker": three_days, "alerts": three_days}, queued=4, oldest=99)
    response = _run(health.background_ok())
    assert response.status_code == 503
    assert json.loads(response.body) == {"ok": False}         # no names, times or counts


def test_the_public_route_is_quiet_when_the_state_is_unknown(use_db):
    from apps.api.src.routes import health
    use_db(has_table=False, beats={})
    assert _run(health.background_ok()) == {"ok": True}
    use_db(beats={"scheduler": 10})                           # worker never reported
    assert _run(health.background_ok()) == {"ok": True}


def test_the_public_route_answers_503_when_the_database_cannot_be_read(monkeypatch):
    from apps.api.src.routes import health
    def boom():
        raise RuntimeError("database is down")
    monkeypatch.setattr(bg, "get_pg_conn", boom)
    bg.invalidate_cache()
    response = _run(health.background_ok())
    assert response.status_code == 503 and json.loads(response.body) == {"ok": False}


def test_the_detail_route_needs_sign_in(use_db, monkeypatch):
    from fastapi import HTTPException
    from apps.api.src.routes import health
    use_db()
    monkeypatch.setattr(health, "_signed_in_role", lambda request: (False, None))
    with pytest.raises(HTTPException) as err:
        _run(health.background(_request()))
    assert err.value.status_code == 401


def test_the_detail_route_hides_the_instance_from_users_without_system_logs(use_db, monkeypatch):
    from apps.api.src.routes import health
    use_db()
    monkeypatch.setattr(health, "_signed_in_role", lambda request: (True, "viewer"))
    viewer = _run(health.background(_request()))
    assert viewer["ok"] is True and len(viewer["processes"]) == 3
    assert all(p["instance"] is None for p in viewer["processes"])

    monkeypatch.setattr(health, "_signed_in_role", lambda request: (True, "superadmin"))
    admin = _run(health.background(_request()))
    assert all(p["instance"] for p in admin["processes"])


def test_sign_in_is_checked_in_the_handler_because_the_prefix_is_public(monkeypatch):
    """Every /api/health/* path passes the auth middleware and `requires()`.
    Without the handler's own check the detail would be public."""
    from apps.api.src.middleware.auth import is_public_route
    from apps.api.src.routes import health
    assert is_public_route("/api/health/background", "GET") is True
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    assert health._signed_in_role(_request()) == (False, None)
    monkeypatch.setenv("AUTH_REQUIRED", "false")              # local development
    assert health._signed_in_role(_request()) == (True, None)


def test_both_routes_are_declared_to_the_rbac_tables():
    from apps.api.src.routes import health  # noqa: F401  (registers on import)
    from apps.api.src.rbac.routes import PUBLIC_ROUTES, ROUTE_PERMISSIONS
    assert ("GET", "/api/health/background/ok") in PUBLIC_ROUTES
    assert ROUTE_PERMISSIONS[("GET", "/api/health/background")] == "users.read_self"


def test_the_public_health_answers_carry_one_flag_only():
    """/api/health and /api/health/config need no sign-in."""
    source = (REPO_ROOT / "apps/api/src/routes/health.py").read_text()
    assert 'runtime["background"] = {"ok": bool(bg["ok"])}' in source
    assert '"background_jobs_ok": background_jobs_ok,' in source
    assert '"pm2_boot_enabled": pm2_boot,' in source


# ── Sync now ─────────────────────────────────────────────────────────


def test_the_sync_response_can_carry_the_warning():
    from apps.api.src.routes.sync import SyncResponse
    quiet = SyncResponse(status="queued", enqueued=True, run_id=7)
    assert quiet.worker_alive is None and quiet.warning is None
    loud = SyncResponse(status="queued", enqueued=True, run_id=7,
                        worker_alive=False, warning=bg.NOT_RUNNING_WARNING)
    assert loud.status == "queued" and loud.enqueued is True      # still queued
    assert "will not start" in loud.warning
    assert "pm2" not in loud.warning                              # no commands for non-admins


def test_the_sync_route_adds_the_warning_only_when_no_worker_runs():
    source = (REPO_ROOT / "apps/api/src/routes/sync.py").read_text()
    assert "worker_alive = worker_alive_or_none()" in source
    assert "warning=NOT_RUNNING_WARNING if worker_alive is False else None" in source


# ── Jobs dashboard ───────────────────────────────────────────────────


def _dashboard_rows(status):
    started = NOW - timedelta(minutes=30)
    return [(1, "sync:demo", status, started, 1_800_000, None, None, None, None)]


class _RowsConn(_Conn):
    def __init__(self, rows):
        self.rows = rows

    def cursor(self):
        rows = self.rows
        return SimpleNamespace(execute=lambda *_a, **_k: None, fetchall=lambda: rows)


@pytest.mark.parametrize("status, worker, expected", [
    ("queued", False, True),       # queued and nothing to pick it up
    ("queued", True, False),
    ("queued", None, False),       # unknown: say nothing
    ("running", False, False),     # only queued runs are flagged
])
def test_queued_runs_are_flagged_when_no_worker_runs(monkeypatch, status, worker, expected):
    from apps.api.src.services import job_dashboard as dash
    monkeypatch.setattr(dash, "get_pg_conn", lambda: _RowsConn(_dashboard_rows(status)))
    monkeypatch.setattr(bg, "worker_alive_or_none", lambda: worker)
    item = dash.get_now_runs()[0]
    assert item.waiting_for_worker is expected


# ── pm2 at boot ──────────────────────────────────────────────────────


def _systemctl(monkeypatch, stdout, returncode):
    import subprocess
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/systemctl")
    calls = []
    def run(cmd, **_k):
        calls.append(cmd)
        return SimpleNamespace(stdout=stdout, returncode=returncode)
    monkeypatch.setattr(subprocess, "run", run)
    return calls


def test_pm2_boot_is_not_asked_when_the_api_is_not_run_by_pm2(monkeypatch):
    monkeypatch.delenv("pm_id", raising=False)
    calls = _systemctl(monkeypatch, "enabled\n", 0)
    assert bg.pm2_boot_enabled(fresh=True) is None
    assert calls == []


@pytest.mark.parametrize("stdout, returncode, expected", [
    ("enabled\n", 0, True),
    ("disabled\n", 1, False),
    ("not-found\n", 4, False),
    ("", 1, False),
])
def test_pm2_boot_reads_the_systemd_unit(monkeypatch, stdout, returncode, expected):
    monkeypatch.setenv("pm_id", "0")
    calls = _systemctl(monkeypatch, stdout, returncode)
    assert bg.pm2_boot_enabled(fresh=True) is expected
    assert calls[0][1:] == ["is-enabled", bg.pm2_boot_unit()]
    assert bg.pm2_boot_unit().startswith("pm2-")


def test_pm2_boot_is_cached(monkeypatch):
    monkeypatch.setenv("pm_id", "0")
    calls = _systemctl(monkeypatch, "enabled\n", 0)
    bg.pm2_boot_enabled(fresh=True)
    bg.pm2_boot_enabled()
    bg.pm2_boot_enabled()
    assert len(calls) == 1


def test_setup_runs_the_startup_command_when_it_can_and_warns_when_it_cannot():
    setup = (REPO_ROOT / "scripts/setup.sh").read_text()
    assert 'pm2 startup systemd -u "$PM2_BOOT_USER" --hp "$HOME"' in setup      # as root
    assert "sudo -n true" in setup                                               # sudo without a password
    assert 'systemctl is-enabled "$PM2_BOOT_UNIT"' in setup                      # checked, not assumed
    assert "pm2 does not start at boot." in setup
    update = (REPO_ROOT / "scripts/update.sh").read_text()
    assert "pm2 does not start at boot" in update
    assert "pm2 reload scheduler --update-env" in update
    assert "pm2 reload jobs-worker --update-env" in update


# ── SDK ──────────────────────────────────────────────────────────────


@pytest.fixture
def sdk_db(monkeypatch):
    import nousviz_sdk
    from nousviz_sdk import jobs

    def _use(**over):
        db = _db(**over)
        monkeypatch.setattr(nousviz_sdk, "get_pg_conn", lambda: _Conn(db))
        jobs._runner_status_cache.update({"at": 0.0, "value": None})
        return db
    yield _use
    jobs._runner_status_cache.update({"at": 0.0, "value": None})


def test_runner_status_is_in_this_sdk():
    from nousviz_sdk import jobs
    if not hasattr(jobs, "runner_status"):
        pytest.skip("the installed nousviz_sdk is older than this checkout")


def test_runner_status_says_the_same_as_core(sdk_db):
    from nousviz_sdk import jobs
    sdk_db(queued=3, oldest=45)
    s = jobs.runner_status()
    assert s["ok"] is True and s["scheduler_alive"] is True and s["worker_alive"] is True
    assert s["queued"] == 3 and s["oldest_queued_seconds"] == 45
    assert set(s["last_seen"]) == {"scheduler", "jobs-worker"} and all(s["last_seen"].values())

    sdk_db(beats={"scheduler": 10, "jobs-worker": 4000})
    s = jobs.runner_status()
    assert s["worker_alive"] is False and s["ok"] is False


def test_runner_status_counts_any_running_worker(sdk_db):
    from nousviz_sdk import jobs
    sdk_db(beats={"scheduler": 10, "jobs-worker": 4000, "jobs-worker-1": 12})
    s = jobs.runner_status()
    assert s["worker_alive"] is True and s["ok"] is True
    sdk_db(beats={"scheduler": 10, "jobs-worker": 4000, "jobs-worker-1": 5000})
    assert jobs.runner_status()["worker_alive"] is False


def test_runner_status_uses_cores_limits():
    from nousviz_sdk import jobs
    assert jobs._SCHEDULER_ALIVE_SEC == bg.ALIVE_THRESHOLD_SEC["scheduler"]
    assert jobs._WORKER_ALIVE_SEC == bg.ALIVE_THRESHOLD_SEC["jobs-worker"]


def test_runner_status_is_unknown_on_a_core_without_the_table(sdk_db):
    from nousviz_sdk import jobs
    sdk_db(has_table=False, beats={}, queued=1, oldest=5)
    s = jobs.runner_status()
    assert s["scheduler_alive"] is None and s["worker_alive"] is None and s["ok"] is None
    assert s["queued"] == 1                                    # the queue is still readable


def test_runner_status_is_unknown_for_a_process_that_never_reported(sdk_db):
    from nousviz_sdk import jobs
    sdk_db(beats={"scheduler": 10})
    s = jobs.runner_status()
    assert s["scheduler_alive"] is True and s["worker_alive"] is None
    assert s["ok"] is True


def test_runner_status_never_raises(monkeypatch):
    import nousviz_sdk
    from nousviz_sdk import jobs

    def boom():
        raise RuntimeError("no broker")
    monkeypatch.setattr(nousviz_sdk, "get_pg_conn", boom)
    jobs._runner_status_cache.update({"at": 0.0, "value": None})
    s = jobs.runner_status()
    assert s["ok"] is None and s["worker_alive"] is None and s["queued"] is None


def test_runner_status_is_cached(sdk_db):
    from nousviz_sdk import jobs
    db = sdk_db()
    jobs.runner_status()
    reads = len(db["statements"])
    jobs.runner_status()
    assert len(db["statements"]) == reads
    jobs.runner_status(fresh=True)
    assert len(db["statements"]) > reads


# ── Migration ────────────────────────────────────────────────────────


def test_the_migration_has_one_row_per_process_and_lets_plugins_read_it():
    up = (REPO_ROOT / "storage/postgres/migrations/082_process_heartbeats.sql").read_text()
    down = (REPO_ROOT / "storage/postgres/migrations/082_process_heartbeats_down.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS process_heartbeats" in up
    assert "process      TEXT        PRIMARY KEY" in up
    assert "GRANT SELECT ON process_heartbeats TO nousviz_plugin" in up
    assert "DROP TABLE IF EXISTS process_heartbeats" in down
