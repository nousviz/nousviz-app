"""Several jobs-workers at once (PM2 `instances`, NOUSVIZ_JOBS_WORKERS).

- A plugin never runs two jobs at once: the claim skips a plugin with a job
  running or being cancelled, and an advisory lock makes that hold when two
  workers claim at the same moment.
- Each instance has its own credential broker socket and heartbeat row.

The claim tests run against a throwaway schema with its own job_runs table,
so they never claim a real queued job.
"""

from __future__ import annotations

import os
import sys
import threading
import uuid
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture(scope="module")
def run_jobs():
    from apps.worker.src import run_jobs as mod
    return mod


# ── Instance number, heartbeat row, broker socket ────────────────────


@pytest.mark.parametrize("raw, n", [(None, 0), ("", 0), ("0", 0), ("1", 1), ("3", 3), ("x", 0), ("-1", 0)])
def test_instance_number(run_jobs, monkeypatch, raw, n):
    if raw is None:
        monkeypatch.delenv("NODE_APP_INSTANCE", raising=False)
    else:
        monkeypatch.setenv("NODE_APP_INSTANCE", raw)
    assert run_jobs._instance_number() == n


def test_first_instance_keeps_the_names_the_rest_of_core_uses(run_jobs, monkeypatch):
    monkeypatch.setenv("NODE_APP_INSTANCE", "0")
    assert run_jobs._heartbeat_name() == "jobs-worker"
    assert run_jobs._instance_socket_path("/opt/nousviz/run/creds.sock") == "/opt/nousviz/run/creds.sock"


def test_other_instances_get_their_own_heartbeat_and_socket(run_jobs, monkeypatch):
    monkeypatch.setenv("NODE_APP_INSTANCE", "1")
    assert run_jobs._heartbeat_name() == "jobs-worker-1"
    assert run_jobs._instance_socket_path("/opt/nousviz/run/creds.sock") == "/opt/nousviz/run/creds-1.sock"
    monkeypatch.setenv("NODE_APP_INSTANCE", "2")
    assert run_jobs._instance_socket_path("/x/run/creds.sock") == "/x/run/creds-2.sock"


def test_broker_socket_comes_from_the_instance_path(run_jobs):
    src = (REPO_ROOT / "apps/worker/src/run_jobs.py").read_text()
    assert 'socket_path = _instance_socket_path(os.environ.get("NOUSVIZ_CREDS_SOCKET", DEFAULT_SOCKET_PATH))' in src
    # Subprocesses are told their own worker's socket, never the default.
    assert '"NOUSVIZ_CREDS_SOCKET": _broker._socket_path' in src


def test_pm2_starts_two_workers_unless_told_otherwise():
    eco = (REPO_ROOT / "ecosystem.config.js").read_text()
    assert "instances: JOBS_WORKERS," in eco
    assert 'exec_mode: "fork"' in eco and "merge_logs: true" in eco
    for script in ("scripts/update.sh", "scripts/deploy-local.sh"):          # a reload keeps pm2's old count
        assert "scripts/pm2-jobs-workers.sh" in (REPO_ROOT / script).read_text()


@pytest.mark.parametrize("raw, n", [(None, 2), ("", 2), ("1", 1), ("3", 3), ("08", 8), ("0", 1), ("x", 1), ("3x", 1),
                                    ("-2", 1)])
def test_worker_count_rule_matches_in_js_and_bash(raw, n):
    """ecosystem.config.js and scripts/pm2-jobs-workers.sh read NOUSVIZ_JOBS_WORKERS the same way."""
    import shutil
    import subprocess
    env = {k: v for k, v in os.environ.items() if k != "NOUSVIZ_JOBS_WORKERS"}
    if raw is not None:
        env["NOUSVIZ_JOBS_WORKERS"] = raw
    if shutil.which("node"):
        js = subprocess.run(["node", "-e", "const c=require('./ecosystem.config.js');"
                             "console.log(c.apps.find(a=>a.name==='jobs-worker').instances)"],
                            cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=True)
        assert int(js.stdout.strip()) == n
    script = (REPO_ROOT / "scripts/pm2-jobs-workers.sh").read_text()
    rule = script[script.index('raw="${NOUSVIZ_JOBS_WORKERS:-2}"'):script.index("running() {")]
    sh = subprocess.run(["bash", "-c", rule + 'echo "$want"'], env=env, capture_output=True, text=True, check=True)
    assert int(sh.stdout.strip()) == n


# ── Claims ───────────────────────────────────────────────────────────


def _connect(schema: str | None = None):
    import psycopg2
    from dotenv import load_dotenv
    load_dotenv(REPO_ROOT / ".env")
    kw = dict(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "nousviz"),
        user=os.environ.get("POSTGRES_USER", "nousviz"),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        connect_timeout=3,
    )
    if schema:
        kw["options"] = f"-c search_path={schema}"
    return psycopg2.connect(**kw)


@pytest.fixture
def scratch():
    """A schema with an empty job_runs shaped like the real one."""
    try:
        admin = _connect()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Postgres not reachable: {e}")
    admin.autocommit = True
    cur = admin.cursor()
    cur.execute("SELECT to_regclass('public.job_runs')")
    if cur.fetchone()[0] is None:
        admin.close()
        pytest.skip("job_runs table does not exist — apply migrations first")
    schema = f"test_jobs_{uuid.uuid4().hex[:10]}"
    cur.execute(f"CREATE SCHEMA {schema}")
    cur.execute(f"CREATE TABLE {schema}.job_runs (LIKE public.job_runs INCLUDING DEFAULTS)")
    conns: list = []

    def connect():
        c = _connect(schema)
        conns.append(c)
        return c

    try:
        yield connect
    finally:
        for c in conns:
            c.close()
        cur.execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


def _add(conn, job_id: str, status: str = "queued", age_s: int = 0) -> int:
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO job_runs (job_id, status, source, started_at)
           VALUES (%s, %s, 'test', now() - make_interval(secs => %s)) RETURNING id""",
        (job_id, status, age_s),
    )
    conn.commit()
    return cur.fetchone()[0]


def _claim(run_jobs, conn, worker: str = "w0"):
    row = run_jobs._claim_one(conn.cursor(), worker)
    conn.commit()
    return None if row is None else (row[0], row[1])


def test_claims_oldest_first_and_skips_a_busy_plugin(run_jobs, scratch):
    c = scratch()
    _add(c, "sync:scraper", status="running")
    waiting = _add(c, "sync:scraper", age_s=300)                  # same plugin, oldest: must wait
    other = _add(c, "sync:hubspot", age_s=200)
    later = _add(c, "sync:mailgun", age_s=100)
    assert _claim(run_jobs, c) == (other, "sync:hubspot")
    assert _claim(run_jobs, c) == (later, "sync:mailgun")
    assert _claim(run_jobs, c) is None                              # only the busy plugin is left
    cur = c.cursor()
    cur.execute("UPDATE job_runs SET status = 'success' WHERE job_id = 'sync:scraper' AND status = 'running'")
    c.commit()
    assert _claim(run_jobs, c) == (waiting, "sync:scraper")


def test_a_hook_waits_for_its_plugins_sync(run_jobs, scratch):
    c = scratch()
    _add(c, "sync:scraper", status="running")
    hook = _add(c, "hook:scraper:on_credentials_saved")
    assert _claim(run_jobs, c) is None
    c.cursor().execute("UPDATE job_runs SET status = 'error' WHERE job_id = 'sync:scraper'")
    c.commit()
    assert _claim(run_jobs, c) == (hook, "hook:scraper:on_credentials_saved")


def test_cancelling_blocks_and_paused_does_not(run_jobs, scratch):
    c = scratch()
    _add(c, "sync:a", status="cancelling")
    _add(c, "sync:a")
    _add(c, "sync:b", status="paused")
    b = _add(c, "sync:b")
    assert _claim(run_jobs, c) == (b, "sync:b")
    assert _claim(run_jobs, c) is None


def test_two_workers_claiming_at_once_never_start_one_plugin_twice(run_jobs, scratch):
    """Worker A claims and has not committed; worker B claims meanwhile.
    Without the advisory lock B would see nothing running and take the
    plugin's second queued run."""
    a, b = scratch(), scratch()
    first = _add(a, "sync:scraper", age_s=20)
    _add(a, "sync:scraper", age_s=10)                               # queue_after: one after another
    other = _add(a, "sync:hubspot", age_s=5)

    row_a = run_jobs._claim_one(a.cursor(), "worker-a")             # lock held until A commits
    assert row_a[0] == first
    got: dict = {}
    t = threading.Thread(target=lambda: got.setdefault("b", _claim(run_jobs, b, "worker-b")))
    t.start()
    t.join(timeout=1.0)
    assert t.is_alive(), "B should wait for A's claim to commit"
    a.commit()
    t.join(timeout=10)
    assert not t.is_alive()
    assert got["b"] == (other, "sync:hubspot")
    cur = a.cursor()
    cur.execute("SELECT count(*) FROM job_runs WHERE job_id = 'sync:scraper' AND status = 'running'")
    assert cur.fetchone()[0] == 1
