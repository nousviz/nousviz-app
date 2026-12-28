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


def _stored(layout, owner="u1", widgets=None):
    return {"id": "d1", "name": "Old", "slug": "old", "description": None, "layout": layout, "owner": owner,
            "updated_at": "2026-12-01",
            "widgets": widgets or [{"type": "kpi", "config": {"custom_sql": "SELECT 1 AS value"},
                                    "position": {"row": 0, "col": 0, "width": 1}}]}


class _Db:
    """Records the statements; `sql` / `params` are the first one's, and
    `found` is what RETURNING gives."""
    def __init__(self, found=("d1",)):
        self.found, self.sql, self.params, self.all = found, None, None, []

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def cursor(self): return self

    def execute(self, sql, params):
        self.all.append((sql, params))
        if self.sql is None:
            self.sql, self.params = sql, params

    def fetchone(self):
        return self.found


@pytest.fixture
def stored(monkeypatch):
    """A dashboard someone made in the builder, which this person may edit."""
    from apps.api.src import db
    box = {"d": _stored({"db_engine": "clickhouse"}, owner="someone-else"), "db": _Db(), "can_edit": True}
    monkeypatch.setattr(data, "scope_for", lambda r: data.Scope(
        user=r.state.ai_principal.user, client_name=SCOPE.client_name, plugins=SCOPE.plugins,
        connections=SCOPE.connections))
    monkeypatch.setattr(dash, "_load", lambda user, slug: box["d"])
    monkeypatch.setattr(dash, "_can_edit", lambda user, slug: box["can_edit"])
    monkeypatch.setattr(dash, "_sources", lambda widgets: [])
    monkeypatch.setattr(db, "get_pg_conn", lambda: box["db"])
    from apps.api.src.routes import activity
    box["copies"] = []
    monkeypatch.setattr(activity, "record_activity", lambda action, **k: box["copies"].append((action, k)))
    return box


def _saved(box):
    return json.loads(box["db"].params[2]), json.loads(box["db"].params[3])


def test_anyone_who_may_edit_a_dashboard_adds_to_it_whoever_made_it(stored):
    out = dash.update_dashboard(_req(), {"slug": "old", "add_widgets": [{"type": "kpi", "title": "N", "sql": "SELECT 2 AS value"}]})
    widgets, layout = _saved(stored)
    assert out.structured["widgets"] == 2 and out.structured["added"] == 1
    assert widgets[1]["position"] == {"row": 1, "col": 0, "width": 1}
    assert layout == {"db_engine": "clickhouse"}          # a builder dashboard gets no AI mark
    assert "url" in out.structured and "Give the person the url" in out.text
    # The chat shows the widget just added, of the dashboard's 2.
    shown = out.structured["dashboard"]
    assert shown["total"] == 2 and [i["title"] for i in shown["items"]] == ["N"]
    # Applied only if nobody saved the dashboard since it was read.
    assert "updated_at IS NOT DISTINCT FROM" in stored["db"].sql and stored["db"].params[-2:] == ("d1", "2026-12-01")


def test_an_ai_made_dashboard_notes_the_latest_change(stored):
    stored["d"] = _stored({"ai": {"app": "Claude Code", "grant": "g0"}})
    dash.update_dashboard(_req(), {"slug": "old", "name": "New"})
    assert _saved(stored)[1]["ai"]["grant"] == "g1" and stored["db"].params[0] == "New"


def test_people_who_may_only_open_a_dashboard_cant_change_it(stored):
    stored["can_edit"] = False
    with pytest.raises(data.ToolError, match="may open this dashboard but not edit it"):
        dash.update_dashboard(_req(), {"slug": "old", "name": "New"})
    with pytest.raises(data.ToolError, match="role can't create or edit"):
        dash.update_dashboard(_req(role="viewer"), {"slug": "old", "name": "New"})
    assert stored["db"].sql is None


def test_widgets_are_changed_in_place_by_number(stored):
    two = [{"type": "kpi", "config": {"title": "A"}, "position": {"row": 0, "col": 0, "width": 1}},
           {"type": "table", "config": {"title": "B"}, "position": {"row": 0, "col": 1, "width": 3}}]
    stored["d"] = _stored({}, widgets=two)
    out = dash.update_dashboard(_req(), {"slug": "old", "edit_widgets": [
        {"number": 2, "type": "bar_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"}]})
    widgets, _ = _saved(stored)
    assert widgets[0] == two[0] and widgets[1]["type"] == "bar_chart"
    assert widgets[1]["position"] == {"row": 0, "col": 1, "width": 3}      # same place and size
    assert out.structured["edited"] == 1 and [i["title"] for i in out.structured["dashboard"]["items"]] == ["Orders"]
    for bad in (0, 3, True, "2"):
        with pytest.raises(data.ToolError, match="isn't a widget number"):
            dash.update_dashboard(_req(), {"slug": "old", "edit_widgets": [{"number": bad, "type": "text", "text": "x"}]})


def test_only_a_superadmin_removes_or_replaces_widgets(stored):
    for args in ({"remove_widgets": [1]}, {"widgets": [{"type": "text", "text": "x"}]}):
        for role in ("analyst", "admin"):
            with pytest.raises(data.ToolError, match="Only a superadmin"):
                dash.update_dashboard(_req(role=role), {"slug": "old", **args})
    assert stored["db"].sql is None

    rows = [{"type": "kpi", "config": {}, "position": {"row": r, "col": 0, "width": 1}} for r in (0, 1, 2)]
    stored["d"] = _stored({}, widgets=rows)
    out = dash.update_dashboard(_req(role="superadmin"), {"slug": "old", "remove_widgets": [2]})
    widgets, _ = _saved(stored)
    assert out["removed"] == 1 and out["widgets"] == 2
    assert [w["position"]["row"] for w in widgets] == [0, 1]          # the empty row closes up
    with pytest.raises(data.ToolError, match="listed twice"):
        dash.update_dashboard(_req(role="superadmin"), {"slug": "old", "remove_widgets": [1, 1]})
    with pytest.raises(data.ToolError, match="both edited and removed"):
        dash.update_dashboard(_req(role="superadmin"), {"slug": "old", "remove_widgets": [1],
                                                        "edit_widgets": [{"number": 1, "type": "text", "text": "x"}]})
    with pytest.raises(data.ToolError, match="alone"):
        dash.update_dashboard(_req(role="superadmin"), {"slug": "old", "widgets": [{"type": "text", "text": "x"}],
                                                        "add_widgets": [{"type": "text", "text": "y"}]})


def test_only_a_superadmin_deletes_a_dashboard(stored):
    for role in ("analyst", "admin"):
        with pytest.raises(data.ToolError, match="Only a superadmin can delete a dashboard"):
            dash.delete_dashboard(_req(role=role), {"slug": "old"})
    with pytest.raises(data.ToolError, match="connect it again"):
        dash.delete_dashboard(_req(scopes=("read",), role="superadmin"), {"slug": "old"})
    assert stored["db"].sql is None
    assert dash.delete_dashboard(_req(role="superadmin"), {"slug": "old"}) == {"deleted": "old", "name": "Old", "widgets": 1}
    assert stored["db"].sql.startswith("DELETE FROM user_dashboards WHERE id = %s::uuid") and stored["db"].params == ("d1",)
    stored["db"].found = None
    with pytest.raises(data.ToolError, match="deleted meanwhile"):
        dash.delete_dashboard(_req(role="superadmin"), {"slug": "old"})


def test_an_ai_edit_never_overwrites_a_save_made_meanwhile(stored):
    stored["db"].found = None      # the row changed: no update
    with pytest.raises(data.ToolError, match="changed while"):
        dash.update_dashboard(_req(), {"slug": "old", "name": "New"})


def test_reading_a_dashboard_numbers_its_widgets_and_says_what_this_person_may_do(stored):
    out = dash.get_dashboard(_req(), {"slug": "old"})
    assert out["widgets"][0]["number"] == 1 and out["can_edit"] is True and out["can_remove"] is False
    assert dash.get_dashboard(_req(role="superadmin"), {"slug": "old"})["can_remove"] is True
    stored["can_edit"] = False
    assert dash.get_dashboard(_req(role="superadmin"), {"slug": "old"})["can_edit"] is False


def test_the_list_says_which_dashboards_this_person_may_edit(monkeypatch):
    from apps.api.src.rbac import resource_acls
    rows = [("i1", "Mine", "mine", None, 1, {}, "u1", None), ("i2", "Shared", "shared", None, 2, {}, "u9", None),
            ("i3", "Other", "other", None, 3, {}, "u9", None)]
    asked = []

    def fake_rows(sql, params):
        asked.append(sql)
        return [("shared",)] if "dashboards.write" in sql else rows
    monkeypatch.setattr(dash, "_rows", fake_rows)
    monkeypatch.setattr(resource_acls, "get_default_policy", lambda t: "allow")
    listed = dash.list_dashboards(_req(), {})["dashboards"]
    assert [d["can_edit"] for d in listed] == [True, True, True] and len(asked) == 1
    # Open by default for reading, but only the owner and grants may edit.
    monkeypatch.setattr(resource_acls, "get_default_policy", lambda t: "deny")
    listed = dash.list_dashboards(_req(), {"editable_only": True})["dashboards"]
    assert [d["slug"] for d in listed] == ["mine", "shared"]
    # An app without the dashboards scope, or a viewer, edits nothing.
    assert dash.list_dashboards(_req(scopes=("read",)), {"editable_only": True})["dashboards"] == []
    assert not any(d["can_edit"] for d in dash.list_dashboards(_req(role="viewer"), {})["dashboards"])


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


# ── Safety nets ──────────────────────────────────────────────────────────

def test_deleting_keeps_a_copy_and_drops_the_dashboards_grants(stored):
    dash.delete_dashboard(_req(role="superadmin"), {"slug": "old"})
    assert stored["db"].all[1] == ("DELETE FROM resource_acls WHERE resource_type = 'dashboard' AND resource_id = %s",
                                   ("old",))
    action, k = stored["copies"][0]
    assert action == "ai_dashboard_deleted" and k["category"] == "ai"
    assert k["detail"]["widgets"] == stored["d"]["widgets"] and k["detail"]["slug"] == "old"


def test_changing_or_removing_widgets_keeps_a_copy_but_adding_does_not(stored):
    dash.update_dashboard(_req(), {"slug": "old", "add_widgets": [{"type": "text", "text": "x"}]})
    assert stored["copies"] == []
    dash.update_dashboard(_req(), {"slug": "old", "edit_widgets": [{"number": 1, "type": "text", "text": "y"}]})
    assert stored["copies"][-1][0] == "ai_dashboard_changed"
    assert stored["copies"][-1][1]["detail"]["widgets"] == stored["d"]["widgets"]      # as it was before


def test_checking_widgets_stops_after_its_time_budget(stored, monkeypatch):
    monkeypatch.setattr(dash, "CHECK_BUDGET_S", -1)
    with pytest.raises(data.ToolError, match="nothing was saved"):
        dash.update_dashboard(_req(), {"slug": "old", "add_widgets": [{"type": "kpi", "title": "N", "sql": "SELECT 2 AS value"}]})
    with pytest.raises(data.ToolError, match="nothing was saved"):
        dash.create_dashboard(_req(), {"name": "X", "widgets": [{"type": "text", "text": "x"}]})
    assert stored["db"].sql is None


def test_the_list_can_be_searched_and_says_when_it_is_cut(monkeypatch):
    from apps.api.src.rbac import resource_acls
    seen = []
    monkeypatch.setattr(resource_acls, "get_default_policy", lambda t: "allow")
    monkeypatch.setattr(dash, "_rows", lambda sql, params: seen.append((sql, params)) or [])
    dash.list_dashboards(_req(), {"search": "50%_off\\"})
    sql, params = seen[-1]
    assert "d.name ILIKE %s OR d.slug ILIKE %s" in sql and params == ("%50\\%\\_off\\\\%",) * 2
    monkeypatch.setattr(dash, "LIST_LIMIT", 1)
    monkeypatch.setattr(dash, "_rows", lambda sql, params: [("i1", "A", "a", None, 1, {}, "u1", None)])
    assert "search" in dash.list_dashboards(_req(), {})["note"]


def test_ai_apps_create_at_most_so_many_dashboards_a_day(stored, monkeypatch):
    monkeypatch.setattr(dash, "DASHBOARDS_PER_DAY", 2)
    from apps.api.src.routes import dashboards as routes
    monkeypatch.setattr(routes, "_unique_slug", lambda cur, base: base)
    for _ in range(2):
        dash.create_dashboard(_req(), {"name": "X", "widgets": [{"type": "text", "text": "x"}]})
    with pytest.raises(data.ToolError, match="2 dashboards today"):
        dash.create_dashboard(_req(), {"name": "X", "widgets": [{"type": "text", "text": "x"}]})


# ── Date filters ─────────────────────────────────────────────────────────

DATED = "SELECT day, orders FROM o WHERE day >= {{date_from}} AND day < {{date_to}}"


def _create_saving(monkeypatch, args):
    """Create a dashboard; returns (tool result, INSERT params, periods SQL ran for)."""
    from apps.api.src import db
    from apps.api.src.routes import dashboards as routes_dash
    box: dict = {"periods": []}

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return self
        def execute(self, sql, params=None):
            if "INSERT INTO user_dashboards" in sql:
                box["params"] = params

    def run_sql(scope, source, sql, **k):
        box["periods"].append(k.get("period"))
        return data.Rows(["day", "orders"], [["2026-12-01", 3]], False)
    monkeypatch.setattr(data, "run_sql", run_sql)
    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(routes_dash, "_unique_slug", lambda cur, slug: slug)
    monkeypatch.setattr(dash, "_sources", lambda widgets: [])
    out = dash.create_dashboard(_req(), args)
    return out, box.get("params"), box["periods"]


def test_widgets_using_the_period_give_the_dashboard_a_date_filter(monkeypatch):
    out, params, periods = _create_saving(monkeypatch, {"name": "Sales", "widgets": [
        {"type": "line_chart", "title": "Orders", "sql": DATED}]})
    widgets, layout = json.loads(params[3]), json.loads(params[4])
    assert layout["date_filter"] == {"default": "30d"} and layout["ai"]["app"] == "Claude Code"
    assert widgets[0]["config"]["custom_sql"] == DATED           # saved as written
    assert periods == [None]                                    # checked for the default period
    assert "last 30 days" in out.structured["date_filter"]


def test_the_ai_picks_the_period_a_dashboard_opens_on(monkeypatch):
    out, params, periods = _create_saving(monkeypatch, {"name": "Sales", "date_filter": "7d", "widgets": [
        {"type": "line_chart", "title": "Orders", "sql": DATED}]})
    assert json.loads(params[4])["date_filter"] == {"default": "7d"} and periods == ["7d"]
    with pytest.raises(data.ToolError, match="date_filter must be one of"):
        _create_saving(monkeypatch, {"name": "S", "date_filter": "off", "widgets": [
            {"type": "kpi", "title": "N", "sql": "SELECT 1 AS value"}]})


def test_a_date_filter_needs_widgets_that_use_the_period(monkeypatch):
    with pytest.raises(data.ToolError, match="needs widgets whose SQL uses the period"):
        _create_saving(monkeypatch, {"name": "S", "date_filter": "7d", "widgets": [
            {"type": "line_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"}]})
    _, params, _ = _create_saving(monkeypatch, {"name": "S", "widgets": [
        {"type": "line_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"}]})
    assert "date_filter" not in json.loads(params[4])


def test_adding_a_dated_widget_to_a_builder_dashboard_adds_the_filter(stored):
    out = dash.update_dashboard(_req(), {"slug": "old", "add_widgets": [
        {"type": "line_chart", "title": "Orders", "sql": DATED}]})
    _, layout = _saved(stored)
    assert layout == {"db_engine": "clickhouse", "date_filter": {"default": "30d"}}
    assert out.structured["date_filter"] == "30d" and "date_filter_note" in out.structured


def test_the_period_can_be_changed_or_removed_only_when_the_widgets_allow(stored, _fakes):
    dated = [{"type": "line_chart", "config": {"custom_sql": DATED}, "position": {"row": 0, "col": 0, "width": 2}}]
    stored["d"] = _stored({"date_filter": {"default": "30d"}}, widgets=dated)
    dash.update_dashboard(_req(), {"slug": "old", "date_filter": "90d"})
    assert _saved(stored)[1]["date_filter"] == {"default": "90d"}
    with pytest.raises(data.ToolError, match=r"Widgets 1 use \{\{date_from\}\}"):
        dash.update_dashboard(_req(), {"slug": "old", "date_filter": "off"})
    # Off together with an edit that drops the placeholders: allowed.
    stored["db"] = type(stored["db"])()
    out = dash.update_dashboard(_req(), {"slug": "old", "date_filter": "off", "edit_widgets": [
        {"number": 1, "type": "line_chart", "title": "Orders", "sql": "SELECT day, orders FROM o"}]})
    assert "date_filter" not in _saved(stored)[1] and out.structured["date_filter"] == "off"


def test_reading_a_dashboard_says_its_period(stored):
    stored["d"] = _stored({"date_filter": {"default": "7d"}})
    assert dash.get_dashboard(_req(), {"slug": "old"})["date_filter"] == "7d"
    stored["d"] = _stored({})
    assert "date_filter" not in dash.get_dashboard(_req(), {"slug": "old"})
