"""P237 follow-up: Postgres figures, route permission, plugin-row filter, fresh throttle."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import query_drivers as qd  # noqa: E402
from apps.api.src.services import database_resources as dr  # noqa: E402

MB = 1024 * 1024


def answering(cls, answers):
    class D(cls):
        def run(self, sql, params=None, *, timeout_s=0, max_rows=0, sandbox_role=False):
            for piece, rows in answers.items():
                if piece in sql:
                    if isinstance(rows, Exception):
                        raise rows
                    return rows
            raise qd.QueryError("not allowed")
    return D({})


POSTGRES = {
    "server_version": [{"version": "16.4", "up": 7200, "max_conn": 100}],
    "pg_database_size": [{"b": 300 * MB}],
    "pg_stat_activity": [{"n": 4}],
    "pg_stat_database": [{"b": 12 * MB}],
    "pg_class": [{"s": "public", "t": "orders", "b": 50 * MB, "n": 1000},
                 {"s": "audit", "t": "log", "b": 20 * MB, "n": 5}],
}


def test_postgres_figures():
    r = answering(qd.PostgresDriver, POSTGRES).resources()
    assert (r.version, r.uptime_seconds, r.queries_limit) == ("16.4", 7200, 100)
    assert (r.data_size_mb, r.queries_running, r.temp_written_mb) == (300, 4, 12)
    assert r.memory_used_mb is None and r.memory_limit_mb is None and r.disk_free_gb is None
    assert r.largest_tables == [{"name": "orders", "size_mb": 50, "rows": 1000},
                                {"name": "audit.log", "size_mb": 20, "rows": 5}]


def test_postgres_figure_that_may_not_be_read_is_missing_not_zero():
    r = answering(qd.PostgresDriver, {"server_version": POSTGRES["server_version"]}).resources()
    assert r.version == "16.4"
    for f in ("data_size_mb", "queries_running", "temp_written_mb"):
        assert getattr(r, f) is None, f
    assert r.largest_tables == []


def test_postgres_unreachable_raises_rather_than_showing_empty_figures():
    import pytest
    with pytest.raises(qd.ConnectionMissing):
        answering(qd.PostgresDriver, {"server_version": qd.ConnectionMissing("down")}).resources()


def test_route_needs_system_audit():
    from apps.api.src.rbac.routes import ROUTE_PERMISSIONS
    from apps.api.src.routes import system  # noqa: F401  (registers its routes)
    assert ROUTE_PERMISSIONS[("GET", "/api/system/resources")] == "system.audit"


def test_plugin_credential_rows_are_not_listed(monkeypatch):
    seen = []

    class Cur:
        def execute(self, sql, *a):
            seen.append(sql)

        def fetchall(self):
            return []

    class Conn:
        def cursor(self):
            return Cur()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import apps.api.src.db as db
    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    assert dr._connections() == []
    assert "name NOT LIKE 'plugin:%'" in seen[0]


def test_fresh_is_throttled_but_the_first_one_runs(monkeypatch):
    from apps.api.src.routes import system
    calls = []
    monkeypatch.setattr(system, "_collect_resources_snapshot", lambda: calls.append(1) or {"n": len(calls)})
    monkeypatch.setattr(system, "_RESOURCES_CACHE", {"snapshot": None, "computed_at": 0.0})
    clock = [1000.0]
    monkeypatch.setattr(system._time_for_resources, "monotonic", lambda: clock[0])
    get = lambda fresh: system.get_system_resources(None, fresh=fresh, _=None)
    assert get(True) == {"n": 1}            # nothing cached: runs
    clock[0] += 2
    assert get(True) == {"n": 1}            # too soon: cached
    clock[0] += 4
    assert get(True) == {"n": 2}            # 6 s later: runs
    clock[0] += 10
    assert get(False) == {"n": 2}           # normal path still uses the 30 s cache
