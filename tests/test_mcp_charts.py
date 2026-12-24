"""Charts in chat: nousviz_show_chart, the ui://nousviz/chart page, and the
chart links it gives. No database: SQL runs and the ai_charts table are
faked. Live checks run against a dev database by hand."""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import db  # noqa: E402
from apps.api.src.mcp import charts, data, server  # noqa: E402
from apps.api.src.routes import ai as ai_routes  # noqa: E402

SCOPE = data.Scope(user={"id": "u1", "role": "analyst"}, client_name="Claude Code", plugins=frozenset({"plug-a"}),
                   connections={"c1": {"id": "c1", "name": "Shop", "engine": "mysql"}})


class _Conn:
    """A fake connection that records what was executed in the ai_charts table."""
    def __init__(self, store, fail=False):
        self.store, self.fail, self.row = store, fail, None

    def __enter__(self):
        if self.fail:
            raise RuntimeError('relation "ai_charts" does not exist')
        return self

    def __exit__(self, *a):
        return False

    def cursor(self):
        return self

    def execute(self, sql, params):
        self.store.append((sql, params))
        if sql.startswith("SELECT spec"):
            self.row = self.store_row(params)

    def store_row(self, params):
        chart_id, user_id = params
        for sql, p in self.store:
            if sql.startswith("INSERT INTO ai_charts") and p[0] == chart_id and p[1] == user_id:
                return (json.loads(p[3]), p[2], datetime(2026, 12, 24, tzinfo=timezone.utc))
        return None

    def fetchone(self):
        return self.row

    def commit(self):
        pass


@pytest.fixture
def store(monkeypatch):
    rows: list = []
    monkeypatch.setattr(db, "get_pg_conn", lambda: _Conn(rows))
    return rows


@pytest.fixture(autouse=True)
def _fakes(monkeypatch):
    monkeypatch.setattr(server, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    monkeypatch.setattr(charts, "chart_url", lambda cid: f"http://nousviz.test/charts/{cid}")

    def run_sql(scope, source, sql, **k):
        if "AS value" in sql:
            return data.Rows(["value"], [[42]], False)
        n = 45 if "many" in sql else 3
        return data.Rows(["day", "orders"], [[f"2026-12-{i + 1:02d}", i] for i in range(n)], False)
    monkeypatch.setattr(data, "run_sql", run_sql)


def _req(scopes=("read",)):
    p = SimpleNamespace(user={"id": "u1", "role": "analyst"}, scopes=frozenset(scopes), grant_id="g1",
                        client_name="Claude Code")
    return SimpleNamespace(state=SimpleNamespace(ai_principal=p), headers={})


def _rpc(method, params=None, req=None):
    return server.handle_message(req or _req(), {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def _show(args):
    return _rpc("tools/call", {"name": "nousviz_show_chart", "arguments": args})["result"]


# ── The tool and its page ────────────────────────────────────────────────

def test_the_tool_points_at_the_chart_page_and_is_read_only():
    listed = {t["name"]: t for t in _rpc("tools/list")["result"]["tools"]}
    tool = listed["nousviz_show_chart"]
    assert tool["_meta"] == {"ui": {"resourceUri": "ui://nousviz/chart"}}
    assert tool["annotations"]["readOnlyHint"]
    assert set(tool["inputSchema"]["required"]) == {"type", "title", "sql"}
    # The dashboard tools draw the dashboard they saved; the others draw nothing.
    drawn = {"nousviz_show_chart", "nousviz_create_dashboard", "nousviz_update_dashboard"}
    assert all(listed[n]["_meta"] == tool["_meta"] for n in drawn)
    assert all("_meta" not in t for name, t in listed.items() if name not in drawn)


def test_the_server_offers_the_chart_page_as_an_mcp_app_resource():
    caps = _rpc("initialize", {"protocolVersion": "2025-06-18"})["result"]["capabilities"]
    assert "resources" in caps
    listed = _rpc("resources/list")["result"]["resources"]
    assert [r["uri"] for r in listed] == ["ui://nousviz/chart"]
    content = _rpc("resources/read", {"uri": "ui://nousviz/chart"})["result"]["contents"][0]
    assert content["mimeType"] == "text/html;profile=mcp-app" and content["text"].startswith("<!DOCTYPE html>")
    assert _rpc("resources/templates/list")["result"]["resourceTemplates"] == []
    assert _rpc("resources/read", {"uri": "ui://nousviz/other"})["error"]["code"] == -32002


def test_the_chart_page_loads_nothing_from_outside():
    page = charts.chart_page()
    assert not re.search(r"<script[^>]+src=", page, re.I)
    assert not re.search(r"<link[^>]+href=", page, re.I)
    assert "@import" not in page and "innerHTML" not in page


# ── What a call returns ──────────────────────────────────────────────────

def test_a_chart_comes_with_its_link_its_data_and_what_saving_it_sends(store):
    out = _show({"type": "line_chart", "title": "Orders per day", "sql": "SELECT day, orders FROM o", "source": "c1"})
    assert not out["isError"]
    text, sc = out["content"][0]["text"], out["structuredContent"]
    chart_id = sc["url"].rsplit("/", 1)[1]
    assert text.startswith('Line chart "Orders per day", 3 rows.\nOpen it in NousViz: http://nousviz.test/charts/')
    assert "give the person the link" in text and '"columns":["day","orders"]' in text
    assert sc["x"] == "day" and sc["y"] == ["orders"] and sc["rows"][0] == ["2026-12-01", 0]
    assert sc["widget"] == {"type": "line_chart", "title": "Orders per day", "sql": "SELECT day, orders FROM o",
                            "source": "c1", "x": "day", "y": ["orders"]}
    insert = next(p for sql, p in store if sql.startswith("INSERT INTO ai_charts"))
    assert insert[0] == chart_id and insert[1] == "u1" and insert[2] == "Claude Code"
    assert json.loads(insert[3]) == {"type": "line_chart", "title": "Orders per day", "sql": "SELECT day, orders FROM o",
                                     "connection_id": "c1", "db_engine": "mysql", "x": "day", "y": ["orders"]}
    assert any(sql.startswith("DELETE FROM ai_charts WHERE user_id") for sql, _ in store)


def test_the_text_holds_a_preview_and_one_row_reads_as_one_row(store):
    many = _show({"type": "table", "title": "All", "sql": "SELECT many"})
    preview = json.loads(many["content"][0]["text"].splitlines()[-1])
    assert len(preview["rows"]) == charts.TEXT_ROWS and preview["note"] == "First 30 of 45 rows."
    assert len(many["structuredContent"]["rows"]) == 45
    kpi = _show({"type": "kpi", "title": "Orders", "sql": "SELECT count(*) AS value FROM o"})
    assert kpi["content"][0]["text"].startswith('KPI "Orders", 1 row.')
    assert kpi["structuredContent"]["widget"]["source"] == data.NOUSVIZ_SOURCE


def test_the_chart_still_shows_when_its_link_cant_be_saved(monkeypatch):
    monkeypatch.setattr(db, "get_pg_conn", lambda: _Conn([], fail=True))
    out = _show({"type": "bar_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"})
    assert not out["isError"] and out["structuredContent"]["url"] is None
    assert "No link this time" in out["content"][0]["text"]


def test_bad_charts_come_back_to_the_ai(store):
    out = _show({"type": "pie_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"})
    assert out["isError"]
    out = _show({"type": "kpi", "title": "Orders", "sql": "SELECT day FROM o"})
    assert out["isError"] and "column named value" in out["content"][0]["text"]
    assert not any(sql.startswith("INSERT") for sql, _ in store)


# ── Opening a link ───────────────────────────────────────────────────────

def test_a_link_opens_only_for_the_person_it_was_made_for(store, monkeypatch):
    sc = _show({"type": "line_chart", "title": "Orders", "sql": "SELECT day, orders FROM o", "source": "c1"})["structuredContent"]
    chart_id = sc["url"].rsplit("/", 1)[1]
    monkeypatch.setattr(ai_routes, "get_pg_conn", lambda: _Conn(store))

    monkeypatch.setattr(ai_routes, "get_me", lambda r: {"id": "u1"})
    got = ai_routes.get_chart(chart_id, SimpleNamespace(), None)
    assert (got.title, got.type, got.connection_id, got.db_engine, got.x, got.y, got.client_name) == \
        ("Orders", "line_chart", "c1", "mysql", "day", ["orders"], "Claude Code")

    monkeypatch.setattr(ai_routes, "get_me", lambda r: {"id": "u2"})
    for cid in (chart_id, "no-such-chart", "x" * 65):
        with pytest.raises(HTTPException) as e:
            ai_routes.get_chart(cid, SimpleNamespace(), None)
        assert e.value.status_code == 404
