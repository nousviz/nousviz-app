"""/api/query on ClickHouse / MySQL picks a connection: the one asked for
(`connection_id`), else the engine's default, else its oldest active one, as
alerts and the query drivers do. No database: the cursor is faked."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.routes.query import QueryRequest, _pick_connection  # noqa: E402


class Cur:
    def __init__(self, row):
        self.row, self.calls = row, []

    def execute(self, sql, params=None):
        self.calls.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.row


def test_no_connection_id_uses_the_default_then_the_oldest_active_one():
    cur = Cur(({"host": "h"}, "c1"))
    assert _pick_connection(cur, "clickhouse", None) == ({"host": "h"}, "c1")
    sql, params = cur.calls[0]
    assert "is_active IS NOT FALSE" in sql and sql.endswith("ORDER BY is_default DESC, created_at LIMIT 1")
    assert params == ("clickhouse",)


def test_no_connection_at_all_says_so():
    with pytest.raises(HTTPException) as e:
        _pick_connection(Cur(None), "mysql", None)
    assert e.value.status_code == 503 and "No mysql connection" in e.value.detail


def test_a_connection_id_picks_that_connection_of_that_engine():
    cur = Cur(({"host": "h2"}, "c2", True))
    assert _pick_connection(cur, "mysql", "c2") == ({"host": "h2"}, "c2")
    sql, params = cur.calls[0]
    assert "id::text = %s AND type = %s" in sql and params == ("c2", "mysql")


def test_an_unknown_or_other_engine_connection_is_404():
    with pytest.raises(HTTPException) as e:
        _pick_connection(Cur(None), "clickhouse", "c-mysql")
    assert e.value.status_code == 404


def test_a_connection_that_is_turned_off_is_refused():
    with pytest.raises(HTTPException) as e:
        _pick_connection(Cur(({}, "c3", False)), "clickhouse", "c3")
    assert e.value.status_code == 409


def test_the_request_accepts_a_connection_id():
    assert QueryRequest(sql="SELECT 1", db_engine="mysql", connection_id="c2").connection_id == "c2"
    assert QueryRequest(sql="SELECT 1").connection_id is None


# ── GET /api/query/connections: what the dashboard builder's "Run on" lists ──

def _list(monkeypatch, user, conns, installed):
    import asyncio
    from apps.api.src.routes import query as q
    from apps.api.src.ai import policy
    monkeypatch.setattr(q, "_query_user", lambda request: user)
    monkeypatch.setattr(q, "_registered_capabilities_cache", lambda: set(installed))
    monkeypatch.setattr(policy, "queryable_connections", lambda u: conns)
    return asyncio.run(q.list_query_connections(request=None, _=None))["connections"]


def test_run_on_lists_only_connections_of_installed_engines(monkeypatch):
    conns = [{"id": "a", "name": "Warehouse", "engine": "clickhouse"},
             {"id": "b", "name": "Shop", "engine": "mysql"}]
    got = _list(monkeypatch, {"id": "u1", "role": "analyst"}, conns, {"mysql"})
    assert got == [{"id": "b", "name": "Shop", "engine": "mysql"}]


def test_run_on_is_empty_without_a_user(monkeypatch):
    conns = [{"id": "a", "name": "Warehouse", "engine": "clickhouse"}]
    assert _list(monkeypatch, None, conns, {"clickhouse"}) == []
