"""AI apps create dashboards. No database: SQL runs and the
dashboards table are faked. Live checks run against a dev database by hand."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.mcp import dashboards as dash, data, server  # noqa: E402

SCOPE = data.Scope(user={"id": "u1", "role": "analyst"}, client_name="Claude Code", plugins=frozenset({"plug-a"}),
                   connections={"c1": {"id": "c1", "name": "Shop", "engine": "mysql"}})


@pytest.fixture(autouse=True)
def _fakes(monkeypatch):
    monkeypatch.setattr(server, "_audit", lambda *a, **k: None)
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    ran = []

    def run_sql(scope, source, sql, **k):
        ran.append((source.connection_id, sql))
        if "fail" in sql:
            raise data.ToolError("column \"nope\" does not exist")
        if "AS value" in sql:
            return data.Rows(["value"], [[42]], False)
        return data.Rows(["day", "orders", "label"], [["2026-12-01", 3, "x"]], False)
    monkeypatch.setattr(data, "run_sql", run_sql)
    return ran


def _req(scopes=("read", "dashboards"), role="analyst"):
    p = SimpleNamespace(user={"id": "u1", "role": role}, scopes=frozenset(scopes), grant_id="g1",
                        client_name="Claude Code")
    return SimpleNamespace(state=SimpleNamespace(ai_principal=p), headers={})


# ── Widgets ──────────────────────────────────────────────────────────────

def test_a_kpi_needs_a_value_column_and_a_known_format():
    w, width = dash.build_widget(SCOPE, {"type": "kpi", "title": "Orders", "sql": "SELECT count(*) AS value FROM t"}, 0)
    assert w == {"type": "kpi", "config": {"label": "Orders", "title": "Orders", "custom_sql": "SELECT count(*) AS value FROM t",
                                           "format": "number"}} and width == "small"
    with pytest.raises(data.ToolError, match="column named value"):
        dash.build_widget(SCOPE, {"type": "kpi", "title": "Orders", "sql": "SELECT day FROM t"}, 0)
    with pytest.raises(data.ToolError, match="format"):
        dash.build_widget(SCOPE, {"type": "kpi", "title": "O", "sql": "SELECT 1 AS value", "format": "euros"}, 0)


def test_a_chart_gets_its_axes_from_its_sql_and_checks_given_ones():
    w, width = dash.build_widget(SCOPE, {"type": "line_chart", "title": "Orders", "sql": "SELECT day, orders, label FROM t"}, 0)
    assert w["config"]["x"] == "day" and w["config"]["y"] == ["orders"] and width == "half"
    with pytest.raises(data.ToolError, match="isn't a column"):
        dash.build_widget(SCOPE, {"type": "bar_chart", "title": "O", "sql": "SELECT day FROM t", "x": "month"}, 0)
    with pytest.raises(data.ToolError, match="aren't columns"):
        dash.build_widget(SCOPE, {"type": "bar_chart", "title": "O", "sql": "SELECT day FROM t", "y": ["revenue"]}, 0)


def test_a_connection_widget_records_its_connection_and_engine(_fakes):
    w, _ = dash.build_widget(SCOPE, {"type": "table", "title": "Orders", "sql": "SELECT day FROM orders", "source": "c1"}, 0)
    assert w["config"]["connection_id"] == "c1" and w["config"]["db_engine"] == "mysql"
    assert _fakes[-1] == ("c1", "SELECT day FROM orders")


def test_broken_sql_and_unknown_sources_come_back_to_the_ai():
    with pytest.raises(data.ToolError, match=r"Widget 2 \(Bad\): its SQL failed: column"):
        dash.build_widget(SCOPE, {"type": "table", "title": "Bad", "sql": "SELECT fail"}, 1)
    with pytest.raises(data.ToolError, match="Unknown source"):
        dash.build_widget(SCOPE, {"type": "table", "title": "T", "sql": "SELECT 1", "source": "c-other"}, 0)


def test_headings_and_text_run_no_sql(_fakes):
    w, width = dash.build_widget(SCOPE, {"type": "heading", "text": "Sales", "level": "h1"}, 0)
    assert w == {"type": "heading", "config": {"text": "Sales", "level": "h1"}} and width == "full"
    assert _fakes == []


def test_widgets_fill_rows_left_to_right_and_headings_start_a_row():
    k = ({"type": "kpi"}, "small")
    placed = dash.lay_out([k, k, k, ({"type": "line_chart"}, "half"), ({"type": "heading"}, "full"),
                           ({"type": "bar_chart"}, "half"), ({"type": "bar_chart"}, "half"), ({"type": "table"}, "full")])
    assert [tuple(w["position"].values()) for w in placed] == [
        (0, 0, 1), (0, 1, 1), (0, 2, 1), (1, 0, 2), (2, 0, 4), (3, 0, 2), (3, 2, 2), (4, 0, 4)]


# ── Permissions ──────────────────────────────────────────────────────────

def test_creating_needs_the_dashboards_scope_and_a_role_that_may_write():
    with pytest.raises(data.ToolError, match="connect it again"):
        dash.require_write(_req(scopes=("read",)))
    with pytest.raises(data.ToolError, match="role can't"):
        dash.require_write(_req(role="viewer"))
    dash.require_write(_req())


def test_an_old_read_only_connection_gets_a_readable_answer():
    out = server.handle_message(_req(scopes=("read",)), {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "nousviz_create_dashboard", "arguments": {"name": "X", "widgets": [{"type": "text", "text": "hi"}]}}})["result"]
    assert out["isError"] and "connect it again" in out["content"][0]["text"]


def _stored(layout, owner="u1"):
    return {"id": "d1", "name": "Old", "slug": "old", "description": None, "layout": layout, "owner": owner,
            "updated_at": "2026-12-01",
            "widgets": [{"type": "kpi", "config": {"custom_sql": "SELECT 1 AS value"}, "position": {"row": 0, "col": 0, "width": 1}}]}


@pytest.mark.parametrize("layout, owner", [({}, "u1"), ({"ai": {"app": "x"}}, "someone-else")])
def test_dashboards_a_person_made_or_owns_elsewhere_are_never_changed(monkeypatch, layout, owner):
    monkeypatch.setattr(dash, "_load", lambda user, slug: _stored(layout, owner))
    with pytest.raises(data.ToolError, match="only dashboards they made"):
        dash.update_dashboard(_req(), {"slug": "old", "name": "New"})


def test_added_widgets_go_below_the_existing_ones(monkeypatch):
    saved = {}
    monkeypatch.setattr(dash, "_load", lambda user, slug: _stored({"ai": {"app": "Claude Code", "grant": "g0"}}))

    class Cur:
        def execute(self, sql, params):
            saved["sql"], saved["params"] = sql, params

        def fetchone(self):
            return ("d1",)

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return Cur()

    from apps.api.src import db
    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(dash, "_sources", lambda widgets: [])
    out = dash.update_dashboard(_req(), {"slug": "old", "add_widgets": [{"type": "kpi", "title": "N", "sql": "SELECT 2 AS value"}]})
    import json
    widgets = json.loads(saved["params"][2])
    assert out.structured["widgets"] == 2 and widgets[1]["position"] == {"row": 1, "col": 0, "width": 1}
    # The chat shows the widget just added, of the dashboard's 2.
    shown = out.structured["dashboard"]
    assert shown["total"] == 2 and [i["title"] for i in shown["items"]] == ["N"]
    assert json.loads(saved["params"][3])["ai"]["app"] == "Claude Code"
    # Applied only if nobody saved the dashboard since it was read.
    assert "updated_at IS NOT DISTINCT FROM" in saved["sql"] and saved["params"][-2:] == ("2026-12-01", "ai")


def test_an_ai_edit_never_overwrites_a_save_made_meanwhile(monkeypatch):
    monkeypatch.setattr(dash, "_load", lambda user, slug: _stored({"ai": {"app": "Claude Code"}}))
    monkeypatch.setattr(dash, "_sources", lambda widgets: [])

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return self
        def execute(self, sql, params): pass
        def fetchone(self): return None      # the row changed: no update

    from apps.api.src import db
    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    with pytest.raises(data.ToolError, match="changed while"):
        dash.update_dashboard(_req(), {"slug": "old", "name": "New"})


def test_the_dashboard_list_is_filtered_in_one_query(monkeypatch):
    from apps.api.src.rbac import permissions, resource_acls
    seen = []
    monkeypatch.setattr(dash, "_rows", lambda sql, params: seen.append((sql, params)) or [])
    monkeypatch.setattr(permissions, "role_has_permission", lambda role, perm: True)
    monkeypatch.setattr(resource_acls, "get_default_policy", lambda t: "deny")
    dash.list_dashboards(_req(), {})
    sql, params = seen[-1]
    assert "resource_acls" in sql and "a.resource_id = d.slug" in sql and params == ("u1", "u1", "analyst")
    monkeypatch.setattr(resource_acls, "get_default_policy", lambda t: "allow")
    dash.list_dashboards(_req(), {})
    assert "resource_acls" not in seen[-1][0] and seen[-1][1] == ()


def test_access_to_one_dashboard_is_checked_by_its_slug(monkeypatch):
    from apps.api.src.rbac import resource_acls
    asked = []
    monkeypatch.setattr(resource_acls, "check_resource_access", lambda u, p, t, rid: asked.append(rid) or True)
    monkeypatch.setattr(dash, "_rows", lambda sql, params: [("uuid-1", "Old", "old", None, [], {}, "someone", None)])
    dash._load({"id": "u1", "role": "analyst"}, "old")
    assert asked == ["old"]


# ── The dashboard drawn in the chat ──────────────────────────────────────

def _create(monkeypatch, widgets):
    from apps.api.src import db
    from apps.api.src.routes import dashboards as routes_dash

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return self
        def execute(self, sql, params=None): pass

    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(routes_dash, "_unique_slug", lambda cur, slug: slug)
    monkeypatch.setattr(dash, "_sources", lambda widgets: [])
    return server.handle_message(_req(), {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "nousviz_create_dashboard", "arguments": {"name": "Sales", "widgets": widgets}}})["result"]


def test_a_new_dashboard_comes_with_its_widgets_data_for_the_chat(monkeypatch):
    out = _create(monkeypatch, [
        {"type": "heading", "text": "Sales"},
        {"type": "kpi", "title": "Orders", "sql": "SELECT count(*) AS value FROM t"},
        {"type": "line_chart", "title": "Per day", "sql": "SELECT day, orders, label FROM t"},
    ])
    assert not out["isError"]
    items = out["structuredContent"]["dashboard"]["items"]
    assert [i["type"] for i in items] == ["heading", "kpi", "line_chart"]
    assert items[1]["rows"] == [[42]] and items[2]["x"] == "day" and items[2]["columns"] == ["day", "orders", "label"]
    # The AI reads the short answer only: no rows in its text.
    text = out["content"][0]["text"]
    assert '"slug":"sales"' in text and "dashboard" not in json.loads(text) and "rows" not in text


def test_widgets_past_the_chat_budget_say_to_open_the_dashboard(monkeypatch):
    monkeypatch.setattr(dash, "PREVIEW_CHARS", 10)
    out = _create(monkeypatch, [{"type": "table", "title": "All", "sql": "SELECT day, orders, label FROM t"}])
    item = out["structuredContent"]["dashboard"]["items"][0]
    assert item["left_out"] and "rows" not in item
