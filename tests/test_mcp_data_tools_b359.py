"""B359: MCP data tools (list, describe, query, compare) and what keeps them
inside what the person's AI may read. No database: drivers and cursors are
faked. The live checks (grants on a real Postgres) are in the B359 notes."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import user_sql  # noqa: E402
from apps.api.src.mcp import compare, data, server, tools  # noqa: E402
from apps.api.src.query_drivers import dialect_for  # noqa: E402
from apps.api.src.services.plugin_grants import ALL_COLUMNS, plan_ai_grants, unknown_ai_names  # noqa: E402


@pytest.fixture(autouse=True)
def _no_activity_log(monkeypatch):
    monkeypatch.setattr(server, "_audit", lambda *a, **k: None)


# ── Grants of the AI role ────────────────────────────────────────────────

def _manifest(ai=None, typ=None, tables=("t_a", "t_b")):
    m = {"databases": {"postgres": {"tables": list(tables)}}}
    if ai is not None:
        m["ai"] = ai
    if typ:
        m["type"] = typ
    return m


COLS = {"t_a": ["id", "email", "amount"], "t_b": ["id", "x"]}


def test_a_plugin_that_does_not_mention_ai_gets_no_grants():
    assert plan_ai_grants(_manifest(), COLS) == {"t_a": None, "t_b": None}
    assert plan_ai_grants(_manifest(ai={"exclude_tables": ["t_b"]}), COLS) == {"t_a": None, "t_b": None}


def test_ai_grants_cover_every_existing_table_of_a_plugin_that_allows_ai():
    assert plan_ai_grants(_manifest(ai={"allowed": True}, tables=("t_a", "t_b", "t_missing")), COLS) == {"t_a": ALL_COLUMNS, "t_b": ALL_COLUMNS}


def test_a_malformed_ai_block_is_reported_in_the_logs(monkeypatch):
    from apps.api.src import log_events
    from apps.api.src.services import plugin_grants
    logged = []
    monkeypatch.setattr(log_events, "log_job_event", lambda *a, **k: logged.append((a, k)))
    plugin_grants._report_bad_ai_block("p1", {"ai": {"allowed": "yes"}})
    plugin_grants._report_bad_ai_block("p2", {"ai": {"allowed": False}})
    plugin_grants._report_bad_ai_block("p3", {})
    assert len(logged) == 1
    (level, message, detail), kw = logged[0]
    assert level == "warning" and message.startswith("p1: the ai: block") and kw == {"source": "ai", "plugin_id": "p1"}


def test_names_an_ai_block_misspells_are_found():
    ai = {"exclude_tables": ["t_c", "t_b"], "exclude_columns": {"t_a": ["emial", "email"], "t_d": ["x"]}}
    assert unknown_ai_names(_manifest(ai=ai), COLS) == ["t_a.emial", "t_c", "t_d"]
    # Declared, but its migration hasn't created it: not a typo.
    late = _manifest(ai={"exclude_tables": ["t_late"], "exclude_columns": {"t_late": ["x"]}}, tables=("t_a", "t_late"))
    assert unknown_ai_names(late, COLS) == []
    assert unknown_ai_names(_manifest(), COLS) == []


def test_the_grant_sync_warns_about_misspelled_names(monkeypatch):
    from apps.api.src import log_events
    from apps.api.src.services import plugin_grants
    logged = []
    monkeypatch.setattr(log_events, "log_job_event", lambda *a, **k: logged.append((a, k)))
    manifests = {"p1": _manifest(ai={"allowed": True, "exclude_columns": {"t_a": ["emial"]}}),
                 "p2": _manifest(ai={"allowed": True, "exclude_columns": {"t_a": ["email"]}})}
    monkeypatch.setattr(plugin_grants, "_read_manifest", manifests.get)

    class Conn:
        def cursor(self):
            return self

        def execute(self, sql, params=None):
            pass

        def fetchone(self):
            return (1,)

        def fetchall(self):
            return list(COLS.items())

        def commit(self):
            pass

        def rollback(self):
            raise AssertionError("the sync failed")

    # The rest of the block still applies: only the typo is not hidden.
    assert plugin_grants.ensure_plugin_ai_grants("p1", conn=Conn())["t_a"] == ["id", "email", "amount"]
    assert plugin_grants.ensure_plugin_ai_grants("p2", conn=Conn())["t_a"] == ["id", "amount"]
    assert len(logged) == 1
    (level, message, detail), kw = logged[0]
    assert level == "warning" and "t_a.emial" in message and detail == {"unknown": ["t_a.emial"]}
    assert kw == {"source": "ai", "plugin_id": "p1"}


def test_hidden_columns_get_no_column_grant_and_hidden_tables_no_grant():
    plan = plan_ai_grants(_manifest(ai={"allowed": True, "exclude_tables": ["t_b"], "exclude_columns": {"t_a": ["email"]}}), COLS)
    assert plan == {"t_a": ["id", "amount"], "t_b": None}


def test_several_tables_and_columns_of_several_tables_can_be_hidden():
    cols = {"t_a": ["id", "email", "phone"], "t_b": ["id", "x", "y"], "t_c": ["id"], "t_d": ["id"], "t_e": ["id"]}
    ai = {"allowed": True, "exclude_tables": ["t_c", "t_d"],
          "exclude_columns": {"t_a": ["email", "phone"], "t_b": ["x"]}}
    assert plan_ai_grants(_manifest(ai=ai, tables=tuple(cols)), cols) == {
        "t_a": ["id"], "t_b": ["id", "y"], "t_c": None, "t_d": None, "t_e": ALL_COLUMNS}


def test_a_table_whose_columns_are_all_hidden_gets_no_grant():
    assert plan_ai_grants(_manifest(ai={"allowed": True, "exclude_columns": {"t_b": ["id", "x"]}}), COLS)["t_b"] is None


@pytest.mark.parametrize("manifest", [
    _manifest(ai={"allowed": False}),
    _manifest(typ="utility"),
    _manifest(ai={"allowed": "yes"}),        # malformed: fail closed
    _manifest(ai={"exclude_table": ["t_a"]}),  # unknown key: fail closed
])
def test_plugins_ruled_out_of_ai_get_no_grants(manifest):
    assert set(plan_ai_grants(manifest, COLS).values()) == {None}


# ── The Postgres sandbox for AI callers ──────────────────────────────────

OWN = {"t_a": "plug-a", "t_b": "plug-b"}


def test_statistics_are_refused_for_everyone():
    for caller in (user_sql.Caller(), user_sql.Caller(ai=True)):
        with pytest.raises(user_sql.SqlRejected) as e:
            user_sql.check_relations([("pg_catalog", "pg_statistic")], caller, OWN)
        assert e.value.status == 403


def test_people_may_still_read_other_catalogs_but_ai_may_not():
    user_sql.check_relations([("pg_catalog", "pg_class")], user_sql.Caller(), OWN)
    for rel in (("pg_catalog", "pg_class"), ("information_schema", "tables"), ("demo", "facts")):
        with pytest.raises(user_sql.SqlRejected):
            user_sql.check_relations([rel], user_sql.Caller(ai=True, allowed_plugins={"plug-a"}), OWN)


def test_ai_reads_only_picked_plugins_tables():
    caller = user_sql.Caller(ai=True, allowed_plugins={"plug-a"})
    user_sql.check_relations([("public", "t_a")], caller, OWN)
    with pytest.raises(user_sql.SqlRejected):
        user_sql.check_relations([("public", "t_b")], caller, OWN)
    with pytest.raises(user_sql.SqlRejected):
        user_sql.check_relations([("public", "users")], caller, OWN)


class _Cur:
    def __init__(self, log, plan):
        self.log, self.plan, self.description = log, plan, None

    def execute(self, sql, params=None):
        self.log.append((sql, params))
        if sql.startswith("EXPLAIN"):
            self._one = ([self.plan],)
        elif not sql.startswith("SET"):
            self.description = [("a", 1), ("a", 1)]
            self._many = [(1, 2), (3, 4)]

    def fetchone(self):
        return self._one

    def fetchmany(self, n):
        return self._many[:n]


class _Conn:
    def __init__(self, plan):
        self.log, self.plan, self.autocommit = [], plan, True

    def cursor(self):
        return _Cur(self.log, self.plan)

    def rollback(self):
        pass

    def close(self):
        pass


def test_ai_sql_runs_as_the_ai_role_with_params_and_keeps_duplicate_columns():
    conn = _Conn({"Plan": {"Relation Name": "t_a", "Schema": "public"}})
    result = user_sql.run_postgres("SELECT a, a FROM t_a WHERE id = %(x)s", user_sql.Caller(ai=True, allowed_plugins={"plug-a"}),
                                   max_rows=5, ownership=OWN, connect=lambda: conn,
                                   params={"x": 1}, rows_as_lists=True)
    assert ("SET LOCAL ROLE nousviz_ai", None) in conn.log
    assert any(sql.startswith("SELECT") and params == {"x": 1} for sql, params in conn.log)
    assert result.columns == ["a", "a"] and result.rows == [[1, 2], [3, 4]]


def test_people_still_run_as_the_query_role():
    conn = _Conn({"Plan": {"Relation Name": "t_a", "Schema": "public"}})
    user_sql.run_postgres("SELECT 1 FROM t_a", user_sql.Caller(), max_rows=5, ownership=OWN, connect=lambda: conn)
    assert ("SET LOCAL ROLE nousviz_query", None) in conn.log


# ── Sources ──────────────────────────────────────────────────────────────

SCOPE = data.Scope(user={"id": "u1", "role": "analyst"}, client_name="Claude Code",
                   plugins=frozenset({"plug-a"}),
                   connections={"c1": {"id": "c1", "name": "Warehouse", "engine": "clickhouse"}})


def test_sources_are_nousviz_or_a_picked_connection_by_id_or_name():
    assert data.resolve_source(SCOPE, None).is_nousviz
    assert data.resolve_source(SCOPE, "NousViz").is_nousviz
    assert data.resolve_source(SCOPE, "c1").connection_id == "c1"
    assert data.resolve_source(SCOPE, "warehouse").engine == "clickhouse"
    with pytest.raises(data.ToolError):
        data.resolve_source(SCOPE, "c-not-picked")


def test_connection_sql_is_checked_before_it_reaches_the_driver(monkeypatch):
    from apps.api.src.routes import query as q
    from apps.api.src.ai import policy
    ran = []
    monkeypatch.setattr(q, "_registered_capabilities_cache", lambda: {"clickhouse"})
    monkeypatch.setattr(policy, "can_query_connection", lambda u, cid: True)
    asts = {"SELECT n FROM t": "SelectWithUnionQuery (children 1)\n ExpressionList (children 1)",
            "SELECT * FROM url('http://x', 'RawBLOB')":
                "SelectWithUnionQuery (children 1)\n ExpressionList (children 1)\n  SelectQuery (children 2)\n"
                "   TablesInSelectQuery (children 1)\n    TablesInSelectQueryElement (children 1)\n"
                "     TableExpression (children 1)\n      Function url (children 1)"}
    monkeypatch.setattr(data, "_driver", lambda s: SimpleNamespace(
        run=lambda sql, params, **k: ran.append(sql) or [{"n": 1}, {"n": 2}],
        explain_ast=lambda sql, params=None: asts.get(sql, "SelectWithUnionQuery")))
    src = data.resolve_source(SCOPE, "c1")
    for bad in ("DELETE FROM t", "SELECT 1; SELECT 2", "SELECT * FROM system.users",
                "SELECT * FROM mysql.user", 'SELECT * FROM "system"."query_log"',
                "SELECT * FROM url('http://x', 'RawBLOB')"):
        with pytest.raises(data.ToolError):
            data.run_sql(SCOPE, src, bad, max_rows=10)
    assert ran == []
    out = data.run_sql(SCOPE, src, "SELECT n FROM t", max_rows=1)
    assert out.columns == ["n"] and out.rows == [[1]] and out.truncated


def test_a_connection_whose_grant_is_gone_is_refused(monkeypatch):
    from apps.api.src.routes import query as q
    from apps.api.src.ai import policy
    monkeypatch.setattr(q, "_registered_capabilities_cache", lambda: {"clickhouse"})
    monkeypatch.setattr(policy, "can_query_connection", lambda u, cid: False)
    with pytest.raises(data.ToolError) as e:
        data.run_sql(SCOPE, data.resolve_source(SCOPE, "c1"), "SELECT 1", max_rows=1)
    assert "no longer" in str(e.value)


def test_postgres_refusals_explain_what_to_do(monkeypatch):
    def refuse(*a, **k):
        raise user_sql.SqlRejected("permission denied for table t_a", 403, from_db=True)
    monkeypatch.setattr(user_sql, "run_postgres", refuse)
    with pytest.raises(data.ToolError) as e:
        data.run_sql(SCOPE, data.resolve_source(SCOPE, None), "SELECT email FROM t_a", max_rows=1)
    assert "hidden from AI" in str(e.value)

    def no_role(*a, **k):
        raise user_sql.SqlRejected('role "nousviz_ai" does not exist', 400, from_db=True)
    monkeypatch.setattr(user_sql, "run_postgres", no_role)
    with pytest.raises(data.ToolError) as e:
        data.run_sql(SCOPE, data.resolve_source(SCOPE, None), "SELECT 1", max_rows=1)
    assert "088_ai_query_role" in str(e.value)


# ── Results for an AI's context ──────────────────────────────────────────

def test_results_are_column_lists_with_rows_as_lists():
    out = data.shape(data.Rows(["a", "b"], [[1, "x"], [2, "y"]], False), source="NousViz")
    assert out == {"source": "NousViz", "columns": ["a", "b"], "rows": [[1, "x"], [2, "y"]], "row_count": 2}


def test_long_text_is_cut_and_big_results_stop_with_a_note(monkeypatch):
    out = data.shape(data.Rows(["t"], [["x" * 2000]], False))
    assert out["rows"][0][0].endswith("…") and len(out["rows"][0][0]) == data.CELL_CHARS + 1
    assert "cut" in out["note"]
    monkeypatch.setattr(data, "RESULT_CHARS", 50)
    out = data.shape(data.Rows(["n"], [[i] * 5 for i in range(100)], False))
    assert out["truncated"] and 0 < out["row_count"] < 100 and "first" in out["note"]


# ── Comparisons ──────────────────────────────────────────────────────────

COLUMNS = [("day", "date"), ("created", "timestamp with time zone"), ("amount", "numeric"),
           ("stage", "text"), ("won", "boolean")]
CUR, PREV = (date(2026, 12, 1), date(2026, 12, 7)), (date(2026, 11, 24), date(2026, 11, 30))


def test_the_previous_period_defaults_to_the_same_length_just_before():
    assert data.periods({"from": "2026-12-01", "to": "2026-12-07"}, None) == (CUR, PREV)
    with pytest.raises(data.ToolError):
        data.periods({"from": "2026-12-07", "to": "2026-12-01"}, None)
    with pytest.raises(data.ToolError):
        data.periods({"from": "last week", "to": "2026-12-01"}, None)


def _args(**kw):
    base = {"date_column": "day", "metrics": [{"agg": "sum", "column": "amount"}, {"agg": "count"}]}
    base.update(kw)
    return base


def test_compare_sql_on_postgres_binds_every_value():
    built = compare.build_compare(dialect_for("postgres"), '"t_a"', COLUMNS,
                                  _args(group_by="stage", filters=[{"column": "stage", "op": "in", "value": ["won", "lost"]},
                                                                   {"column": "won", "op": "eq", "value": "true"}]),
                                  current=CUR, previous=PREV)
    assert 'sum("amount") FILTER (WHERE "day" >= %(c_from)s AND "day" < %(c_end)s) AS "sum_amount"' in built.sql
    assert 'count(*) FILTER (WHERE "day" >= %(p_from)s AND "day" < %(p_end)s) AS "count__previous"' in built.sql
    assert 'GROUP BY "stage"' in built.sql and 'ORDER BY "sum_amount" DESC NULLS LAST' in built.sql
    assert built.params["c_end"] == date(2026, 12, 8) and built.params["w_from"] == date(2026, 11, 24)
    assert built.params["f_0"] == ["won", "lost"] and built.params["f_1"] is True
    assert "won" not in built.sql.replace('"won"', "")  # values only as parameters


def test_compare_sql_on_clickhouse_and_mysql():
    ch = compare.build_compare(dialect_for("clickhouse"), "`db`.`t`", COLUMNS,
                               _args(date_column="created"), current=CUR, previous=PREV)
    assert "sumIf(`amount`, toDate(`created`) >= {c_from:Date}" in ch.sql and "GROUP BY" not in ch.sql
    my = compare.build_compare(dialect_for("mysql"), "`t`", COLUMNS, _args(), current=CUR, previous=PREV)
    assert "SUM(CASE WHEN `day` >= %(c_from)s AND `day` < %(c_end)s THEN `amount` END)" in my.sql


@pytest.mark.parametrize("args, message", [
    (_args(date_column="stage"), "isn't a date"),
    (_args(date_column="nope"), "No column 'nope'"),
    (_args(metrics=[{"agg": "sum", "column": "stage"}]), "number column"),
    (_args(metrics=[{"agg": "median", "column": "amount"}]), "agg must be"),
    (_args(metrics=[{"agg": "sum"}]), "needs a column"),
    (_args(metrics=[{"agg": "count", "as": "x; drop"}]), "letters, digits"),
    (_args(filters=[{"column": "amount", "op": "gt", "value": "lots"}]), "not a number"),
    (_args(filters=[{"column": "stage", "op": "like", "value": "a"}]), "op must be"),
])
def test_compare_refuses_what_it_cant_build(args, message):
    with pytest.raises(data.ToolError) as e:
        compare.build_compare(dialect_for("postgres"), '"t"', COLUMNS, args, current=CUR, previous=PREV)
    assert message in str(e.value)


def test_compare_rows_add_change_and_percent():
    built = compare.build_compare(dialect_for("postgres"), '"t"', COLUMNS, _args(group_by="stage"),
                                  current=CUR, previous=PREV)
    cols, rows = compare.compare_rows(
        built, ["group", "sum_amount", "sum_amount__previous", "count", "count__previous"],
        [["won", 150.0, 100.0, 3, 0], ["lost", None, 20.0, 1, 2]])
    assert cols == ["group", "sum_amount", "sum_amount_previous", "sum_amount_change", "sum_amount_change_pct",
                    "count", "count_previous", "count_change", "count_change_pct"]
    assert rows[0] == ["won", 150.0, 100.0, 50.0, 50.0, 3, 0, 3.0, None]   # from 0: no %
    assert rows[1] == ["lost", None, 20.0, None, None, 1, 2, -1.0, -50.0]


# ── Tools over MCP ───────────────────────────────────────────────────────

def _req():
    principal = SimpleNamespace(grant_id="g1", client_name="Claude Code", user={"id": "u1"})
    return SimpleNamespace(state=SimpleNamespace(ai_principal=principal), headers={})


def _call(name, args=None, req=None):
    return server.handle_message(req or _req(), {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                 "params": {"name": name, "arguments": args or {}}})["result"]


def test_the_data_tools_are_read_only_and_listed():
    listed = {t["name"]: t for t in server.handle_message(
        _req(), {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    data_tools = ["nousviz_whoami", "nousviz_list_tables", "nousviz_describe_table", "nousviz_query", "nousviz_compare"]
    assert all(name in listed and listed[name]["annotations"]["readOnlyHint"] for name in data_tools)


def test_a_tool_error_reaches_the_ai_as_a_readable_result(monkeypatch):
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    out = _call("nousviz_query", {"sql": "SELECT 1", "source": "nope"})
    assert out["isError"] and "Unknown source 'nope'" in out["content"][0]["text"]


def test_tool_calls_are_limited_per_connected_app(monkeypatch):
    monkeypatch.setattr(server, "CALLS_PER_MINUTE", 2)
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    for _ in range(2):
        assert "Too many" not in _call("nousviz_list_tables", {"source": "x"})["content"][0]["text"]
    out = _call("nousviz_list_tables", {"source": "x"})
    assert out["isError"] and "Too many tool calls" in out["content"][0]["text"]
    other = SimpleNamespace(state=SimpleNamespace(ai_principal=SimpleNamespace(grant_id="g2", client_name="x", user={})),
                            headers={})
    assert "Too many" not in _call("nousviz_list_tables", {"source": "x"}, req=other)["content"][0]["text"]


def test_each_call_is_recorded_with_its_sql_and_rows(monkeypatch):
    seen = []
    monkeypatch.setattr(server, "_audit", lambda request, name, args, result, error, ms: seen.append((name, args, result, error)))
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    monkeypatch.setattr(data, "run_sql", lambda scope, source, sql, **k: data.Rows(["n"], [[1]], False))
    out = _call("nousviz_query", {"sql": "SELECT count(*) AS n FROM t_a"})
    assert not out["isError"] and out["structuredContent"]["rows"] == [[1]]
    name, args, result, error = seen[-1]
    assert name == "nousviz_query" and args["sql"].startswith("SELECT") and result["row_count"] == 1 and error is None


def test_describe_leaves_hidden_columns_out_and_samples_only_visible_ones(monkeypatch):
    table = {"plugin": "plug-a", "plugin_name": "Plug A", "table": "t_a",
             "dataset": {"label": "A", "grain": "one row per a", "description": "Read me."}, "rows": 12,
             "columns": [("id", "integer"), ("email", "text"), ("amount", "numeric")], "hidden": frozenset({"email"})}
    sqls = []
    monkeypatch.setattr(data, "scope_for", lambda r: SCOPE)
    monkeypatch.setattr(data, "plugin_tables", lambda scope: [table])
    monkeypatch.setattr(data, "run_sql", lambda scope, source, sql, **k: sqls.append(sql) or data.Rows(["id", "amount"], [[1, 2.0]], False))
    out = _call("nousviz_describe_table", {"table": "t_a"})["structuredContent"]
    assert out["columns"] == [["id", "integer"], ["amount", "numeric"]] and out["hidden_columns"] == 1
    assert out["description"] == "Read me." and out["sample"]["rows"] == [[1, 2.0]]
    assert sqls == ['SELECT "id", "amount" FROM "t_a" LIMIT 3']
    assert "email" not in str(out)
