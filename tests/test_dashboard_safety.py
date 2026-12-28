"""Dashboards in the web app: deleting drops the dashboard's grants, a save
can't overwrite one made since the editor opened, the AI mark survives a
builder save, and every rate limit reads the address nginx saw.
Connections are faked; the layout clause also runs on Postgres when one
is reachable."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.routes import dashboards as mod  # noqa: E402


class _Db:
    """Answers each statement from `answers` in turn; records them all."""
    def __init__(self, *answers):
        self.answers, self.all = list(answers), []

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def cursor(self): return self

    def execute(self, sql, params=None):
        self.all.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.answers.pop(0) if self.answers else None


def test_deleting_a_dashboard_drops_its_grants(monkeypatch):
    db = _Db(("old",))
    monkeypatch.setattr(mod, "get_pg_conn", lambda: db)
    assert mod.delete_dashboard("old", SimpleNamespace(), None) == {"deleted": True}
    assert db.all[1] == ("DELETE FROM resource_acls WHERE resource_type = 'dashboard' AND resource_id = %s", ("old",))


def _row():
    return tuple(None for _ in mod.COLS)


def test_a_save_made_since_the_editor_opened_is_not_overwritten(monkeypatch):
    monkeypatch.setattr(mod, "_serialize", lambda d: d)
    req = mod.DashboardCreate(name="X", base_updated_at="2026-12-25T10:00:00+00:00")
    db = _Db(None, (1,))                      # the guarded UPDATE misses; the dashboard exists
    monkeypatch.setattr(mod, "get_pg_conn", lambda: db)
    with pytest.raises(HTTPException) as e:
        mod.update_dashboard("x", req, SimpleNamespace(), None)
    assert e.value.status_code == 409 and "save anyway" in e.value.detail
    sql, params = db.all[0]
    assert "AND (%s::timestamptz IS NULL OR updated_at = %s::timestamptz)" in sql
    assert params[-2:] == ("2026-12-25T10:00:00+00:00",) * 2
    # Gone altogether: 404, as before.
    monkeypatch.setattr(mod, "get_pg_conn", lambda: _Db(None, None))
    with pytest.raises(HTTPException) as e:
        mod.update_dashboard("x", req, SimpleNamespace(), None)
    assert e.value.status_code == 404
    # Save anyway (no base): unguarded.
    db = _Db(_row())
    monkeypatch.setattr(mod, "get_pg_conn", lambda: db)
    mod.update_dashboard("x", mod.DashboardCreate(name="X"), SimpleNamespace(), None)
    assert db.all[0][1][-2:] == (None, None)


def _layout_expression(monkeypatch) -> str:
    monkeypatch.setattr(mod, "_serialize", lambda d: d)
    db = _Db(_row())
    monkeypatch.setattr(mod, "get_pg_conn", lambda: db)
    mod.update_dashboard("x", mod.DashboardCreate(name="X"), SimpleNamespace(), None)
    sql, _ = db.all[0]
    return re.search(r"layout = (.*?),\s*sources = ", sql, re.S).group(1)


def test_a_builder_save_keeps_the_ai_mark_date_filter_and_engine(monkeypatch):
    expr = _layout_expression(monkeypatch)
    assert "WHERE k IN ('ai', 'date_filter', 'db_engine')" in expr
    try:
        from apps.api.src.query_drivers import PostgresDriver
        conn = PostgresDriver()._connect()
    except Exception:
        pytest.skip("no Postgres")
    old = {"ai": {"app": "Claude"}, "date_filter": {"default": "7d"}, "db_engine": "clickhouse", "other": 1}
    cur = conn.cursor()
    try:
        def saved(new: dict) -> dict:
            cur.execute(f"SELECT {expr} FROM (VALUES (%s::jsonb)) AS t(layout)",
                        (json.dumps(new), json.dumps(old)))  # in the order they appear
            return cur.fetchone()[0]
        # The builder sends no layout: what it doesn't edit stays, the rest goes.
        assert saved({}) == {"ai": {"app": "Claude"}, "date_filter": {"default": "7d"}, "db_engine": "clickhouse"}
        # A layout in the request wins for the keys it has.
        assert saved({"date_filter": {"default": "90d"}})["date_filter"] == {"default": "90d"}
    finally:
        conn.close()


def test_the_list_says_which_ai_app_made_a_dashboard():
    src = (REPO / "apps/api/src/routes/dashboards.py").read_text()
    assert "layout::jsonb -> 'ai' ->> 'app' AS made_by_ai" in src
    from apps.api.src.models.dashboards import DashboardSummary
    assert DashboardSummary(id="1", name="n", slug="s", made_by_ai="Claude").made_by_ai == "Claude"


def test_no_rate_limit_or_log_trusts_the_first_forwarded_address():
    """The first X-Forwarded-For entry is whatever the client wrote: keying
    a limit on it let anyone skip it with a new value per request."""
    first_entry = re.compile(r"""forwarded-for["'][^\n]*\n?[^\n]*split\(["'],["']\)\[0\]""", re.I)
    for path in (REPO / "apps/api/src").rglob("*.py"):
        assert not first_entry.search(path.read_text()), path
    for name in ("auth", "share", "health", "plugins", "activity"):
        assert "_client_ip(request)" in (REPO / f"apps/api/src/routes/{name}.py").read_text()


def test_the_address_is_the_one_nginx_saw():
    from apps.api.src.request_ip import client_ip

    def req(peer, **headers):
        return SimpleNamespace(client=SimpleNamespace(host=peer),
                               headers={k.replace("_", "-"): v for k, v in headers.items()})
    assert client_ip(req("127.0.0.1", x_forwarded_for="6.6.6.6, 203.0.113.9")) == "203.0.113.9"
    assert client_ip(req("198.51.100.7", x_forwarded_for="6.6.6.6")) == "198.51.100.7"
