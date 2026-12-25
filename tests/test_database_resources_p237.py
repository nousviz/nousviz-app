"""P237: resource figures of connected databases — drivers, states, privacy.

No live database: each driver's run() is replaced by recorded answers.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import query_drivers as qd  # noqa: E402
from apps.api.src.services import database_resources as dr  # noqa: E402

MB = 1024 * 1024
SECRET = {"host": "db.internal.example", "user": "svc_reader", "password": "hunter2"}


def answering(cls, answers, cfg=None):
    """A driver whose run() answers by the first matching piece of SQL; an
    exception is raised, and SQL nobody expected is refused."""
    class D(cls):
        def run(self, sql, params=None, *, timeout_s=0, max_rows=0, sandbox_role=False):
            assert timeout_s == qd.RESOURCES_TIMEOUT_S
            for piece, rows in answers.items():
                if piece in sql:
                    if isinstance(rows, Exception):
                        raise rows
                    return rows
            raise qd.QueryError("not allowed")
    return D(cfg or {})


CLICKHOUSE = {
    "uptime()": [{"version": "26.9", "up": 3600}],
    "MemoryTracking": [{"b": str(2048 * MB)}],
    "server_settings": [{"name": "max_server_memory_usage", "value": str(4096 * MB)}, {"name": "max_concurrent_queries", "value": "8"}],
    "metric = 'Query'": [{"n": "3"}],
    "system.disks": [{"total": str(100 * 1024 * MB), "free": str(25 * 1024 * MB)}],
    "GROUP BY t": [{"t": "a.b", "b": str(10 * MB), "n": "7"}],
    "system.parts": [{"b": str(50 * MB)}],
    "system.errors": [{"mem": "41", "at": "1797500000", "busy": "5"}],
}
MYSQL = {
    "VERSION()": [{"version": "8.4.6", "max_conn": 151}],
    "SHOW GLOBAL STATUS": [{"Variable_name": "Uptime", "Value": "60"}, {"Variable_name": "Threads_running", "Value": "3"},
                           {"Variable_name": "Connection_errors_max_connections", "Value": "0"}],
    "memory_global_total": [{"b": 400 * MB}],
    "events_errors_summary": [{"n": 2, "at_": 1797500000}],
    "BASE TABLE": [{"T": "shop.orders", "B": 5 * MB, "N": 3000}],
    "SUM(data_length": [{"B": 6 * MB}],
}


def test_clickhouse_figures():
    r = answering(qd.ClickHouseDriver, CLICKHOUSE).resources()
    assert (r.version, r.uptime_seconds) == ("26.9", 3600)
    assert (r.memory_used_mb, r.memory_limit_mb) == (2048, 4096)
    assert (r.disk_total_gb, r.disk_free_gb, r.data_size_mb) == (100, 25, 50)
    assert (r.queries_running, r.queries_limit) == (3, 8)
    assert (r.memory_errors, r.refused_busy) == (41, 5) and r.last_memory_error_at.startswith("2026-12-17")
    assert r.largest_tables == [{"name": "a.b", "size_mb": 10, "rows": 7}]


def test_mysql_figures_whatever_the_case_of_the_columns():
    r = answering(qd.MySQLDriver, MYSQL).resources()
    assert (r.memory_used_mb, r.memory_limit_mb, r.data_size_mb) == (400, None, 6)
    assert (r.queries_running, r.queries_limit, r.uptime_seconds) == (2, 151, 60)   # less the one asking
    assert (r.memory_errors, r.refused_busy) == (2, 0)
    assert r.largest_tables == [{"name": "shop.orders", "size_mb": 5, "rows": 3000}]


@pytest.mark.parametrize("cls,answers,first", [(qd.ClickHouseDriver, CLICKHOUSE, "uptime()"), (qd.MySQLDriver, MYSQL, "VERSION()")])
def test_a_figure_that_may_not_be_read_is_missing_not_zero(cls, answers, first):
    r = answering(cls, {first: answers[first]}).resources()
    assert r.version
    for f in ("memory_used_mb", "memory_limit_mb", "data_size_mb", "disk_free_gb", "queries_running", "memory_errors",
              "refused_busy", "last_memory_error_at"):
        assert getattr(r, f) is None, f
    assert r.largest_tables == []


def test_no_memory_limit_and_no_errors():
    r = answering(qd.ClickHouseDriver, {**CLICKHOUSE, "server_settings": [{"name": "max_server_memory_usage", "value": "0"}],
                                        "system.errors": [{"mem": "0", "at": "0", "busy": "0"}]}).resources()
    assert r.memory_limit_mb is None and r.queries_limit is None
    assert r.memory_errors == 0 and r.refused_busy == 0 and r.last_memory_error_at is None


def collect(monkeypatch, drivers, rows, **kw):
    monkeypatch.setattr(qd, "DRIVERS", drivers)
    return dr.get_all(lambda: rows, **kw)


def failing(exc):
    class D(qd.QueryDriver):
        engine_label = "X"

        def resources(self):
            raise exc
    return D


def test_each_failure_has_its_reason_and_nothing_leaks(monkeypatch):
    where = "'svc_reader'@'db.internal.example' hunter2"
    drivers = {
        "good": type("G", (qd.QueryDriver,), {"engine_label": "Good", "resources": lambda self: qd.EngineResources(version="1")}),
        "down": failing(qd.ConnectionMissing(f"MySQL is not reachable ((2003, can't connect to {where})).")),
        "denied": failing(qd.ConnectionMissing(f"MySQL is not reachable ((1045, Access denied for user {where})).")),
        "slow": failing(qd.ConnectionMissing(f"not reachable (timed out {where})")),
        "broken": failing(ValueError(where)),
        "plain": type("P", (qd.QueryDriver,), {}),
    }
    kinds = ["down", "good", "denied", "slow", "broken", "plain", "unknown"]
    out = collect(monkeypatch, drivers, [(k, k, k, SECRET, True) for k in kinds] + [("off", "off", "good", SECRET, False)])
    assert {d["id"]: d["state"] for d in out} == {
        "down": "unreachable", "good": "ok", "denied": "denied", "slow": "timeout", "broken": "error",
        "plain": "not_supported", "unknown": "not_supported", "off": "off"}
    assert all((d["resources"] is None) == (d["state"] != "ok") == bool(d["reason"]) for d in out)
    text = json.dumps(out)
    assert not any(v in text for v in SECRET.values())
    assert not any(d["on_this_server"] for d in out)


def test_a_database_that_hangs_does_not_hold_up_the_rest(monkeypatch):
    class Hang(qd.QueryDriver):
        def resources(self):
            time.sleep(1.5)
    good = type("G", (qd.QueryDriver,), {"resources": lambda self: qd.EngineResources(version="1")})
    t = time.monotonic()
    out = collect(monkeypatch, {"hang": Hang, "good": good}, [("h", "h", "hang", {}, True), ("g", "g", "good", {}, True)], deadline_s=0.3)
    assert time.monotonic() - t < 1.2
    assert [d["state"] for d in out] == ["timeout", "ok"]


def test_config_as_text_and_unreadable_connections(monkeypatch):
    good = type("G", (qd.QueryDriver,), {"resources": lambda self: qd.EngineResources(version=self.config["v"])})
    out = collect(monkeypatch, {"good": good}, [("a", "a", "good", '{"v": "9", "host": "127.0.0.1"}', True), ("b", "b", "good", "{not json", True)])
    assert out[0]["resources"]["version"] == "9" and out[0]["on_this_server"]
    assert out[1]["state"] == "error"

    def no_table():
        raise RuntimeError("relation does not exist")
    assert dr.get_all(no_table) == []


def test_response_model_carries_every_driver_field():
    from apps.api.src.models.system import DatabaseFigures
    assert set(DatabaseFigures.model_fields) == set(qd.EngineResources.__dataclass_fields__)


def test_encrypted_passwords_are_decrypted_before_connecting(monkeypatch):
    # Connection passwords are stored as enc:v1:<...>; the driver must get
    # the real password, or every database shows "denied".
    from apps.api.src import connection_secrets
    monkeypatch.setenv("NOUSVIZ_ENCRYPTION_KEY", "0" * 64)
    sealed = connection_secrets.seal_config({"host": "db.example", "password": "hunter2"})
    assert sealed["password"].startswith("enc:v1:")
    seen = {}

    class D(qd.QueryDriver):
        def resources(self):
            seen["password"] = self.config["password"]
            return qd.EngineResources(version="1")

    out = collect(monkeypatch, {"pg": D}, [("a", "a", "pg", sealed, True)])
    assert out[0]["state"] == "ok" and seen["password"] == "hunter2"
