"""Charts in chat: nousviz_show_chart, the ui://nousviz/chart page, and
when apps are told to draw. No database: SQL runs are faked. Live checks
run against a dev database by hand."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.mcp import charts, data, server  # noqa: E402

SCOPE = data.Scope(user={"id": "u1", "role": "analyst"}, client_name="Claude Code", plugins=frozenset({"plug-a"}),
                   connections={"c1": {"id": "c1", "name": "Shop", "engine": "mysql"}})


@pytest.fixture(autouse=True)
def _fakes(monkeypatch):
    monkeypatch.setattr(server, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)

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


def test_a_chart_in_chat_has_no_open_button_and_saves_to_a_new_or_existing_dashboard():
    page = charts.chart_page()
    assert not re.search(r"\bs\.url\b", page)          # single charts: no Open in NousViz
    assert "d.url" in page                            # a dashboard just saved keeps it
    assert "A new dashboard" in page and "An existing dashboard" in page
    assert '"nousviz_list_dashboards", arguments: { editable_only: true }' in page
    assert '"nousviz_update_dashboard", arguments: { slug: chosen.slug, add_widgets: [savedWidget()] }' in page
    assert '"nousviz_create_dashboard", arguments: { name: name, widgets: [savedWidget()] }' in page


# ── What a call returns ──────────────────────────────────────────────────

def test_a_chart_comes_with_its_data_and_what_saving_it_sends_and_no_link():
    out = _show({"type": "line_chart", "title": "Orders per day", "sql": "SELECT day, orders FROM o", "source": "c1"})
    assert not out["isError"]
    text, sc = out["content"][0]["text"], out["structuredContent"]
    assert "url" not in sc and "http" not in text
    assert text.startswith('Line chart "Orders per day", 3 rows, shown in the chat.')
    assert "no link" in text and '"columns":["day","orders"]' in text
    assert sc["x"] == "day" and sc["y"] == ["orders"] and sc["rows"][0] == ["2026-12-01", 0]
    assert sc["widget"] == {"type": "line_chart", "title": "Orders per day", "sql": "SELECT day, orders FROM o",
                            "source": "c1", "x": "day", "y": ["orders"]}


def test_the_text_holds_a_preview_and_one_row_reads_as_one_row():
    many = _show({"type": "table", "title": "All", "sql": "SELECT many"})
    preview = json.loads(many["content"][0]["text"].splitlines()[-1])
    assert len(preview["rows"]) == charts.TEXT_ROWS and preview["note"] == "First 30 of 45 rows."
    assert len(many["structuredContent"]["rows"]) == 45
    kpi = _show({"type": "kpi", "title": "Orders", "sql": "SELECT count(*) AS value FROM o"})
    assert kpi["content"][0]["text"].startswith('KPI "Orders", 1 row, shown')
    assert kpi["structuredContent"]["widget"]["source"] == data.NOUSVIZ_SOURCE


def test_bad_charts_come_back_to_the_ai():
    out = _show({"type": "pie_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"})
    assert out["isError"]
    out = _show({"type": "kpi", "title": "Orders", "sql": "SELECT day FROM o"})
    assert out["isError"] and "column named value" in out["content"][0]["text"]


# ── When charts are offered ──────────────────────────────────────────────

def _init(capabilities):
    from apps.api.src.mcp import server
    out = server.handle_message(None, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": capabilities, "clientInfo": {"name": "t", "version": "1"}}})
    return out["result"]["instructions"]


def test_apps_that_draw_are_told_to_chart_chart_shaped_answers_unasked():
    text = _init({"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": ["text/html;profile=mcp-app"]}}})
    assert "without being asked" in text and "don't chart every reply" in text
    assert "can't draw charts" not in text


def test_other_apps_answer_in_words_and_get_no_chart_links():
    for caps in ({}, {"extensions": {}}, {"extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": ["text/plain"]}}},
                 {"extensions": {"io.modelcontextprotocol/ui": "yes"}}, None, "x"):
        text = _init(caps)
        assert "can't draw charts" in text and "don't call nousviz_show_chart" in text
        assert "without being asked" not in text
    # Links only for dashboards, whatever the app.
    assert "Give a NousViz link only after creating or changing a dashboard" in text
