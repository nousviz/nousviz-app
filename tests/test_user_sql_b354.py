"""B354: SQL a person writes runs read-only as nousviz_query, one statement,
no role or session changes, and only on tables the caller may read.

Before the fix, signed-in /api/query ran as the app role behind a regex, and
even `SET LOCAL ROLE nousviz_query` could be undone from inside the SQL:

    SELECT 1; RESET ROLE; SELECT config FROM connections
    SELECT set_config('role', session_user, true),
           query_to_xml('select config from conn' || 'ections', true, false, '')

No live database is touched: a fake connection records the statements.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import user_sql  # noqa: E402
from apps.api.src.user_sql import Caller, SqlRejected  # noqa: E402

OWNERSHIP = {"hubspot_deals": "hubspot-analytics", "mg_daily": "mailgun-analytics"}


# ── check_statement ──────────────────────────────────────────────────

@pytest.mark.parametrize("sql", [
    "SELECT 1",
    "select count(*) from mg_daily;",
    "SELECT 1;;  ",
    "WITH d AS (SELECT 1 AS x) SELECT x FROM d",
    "(SELECT 1) UNION (SELECT 2)",
    "VALUES (1), (2)",
    "TABLE mg_daily",
    "SELECT ';' AS a, E'\\';' AS b, $q$ ; $q$ AS c, $$;$$ AS d",
    'SELECT 1 AS ";"',
    "SELECT 1 -- ; RESET ROLE\n",
    "SELECT 1 /* outer /* nested ; */ still comment ; */",
    "SELECT $1",
    "SELECT 'it''s; fine'",
])
def test_read_statements_are_accepted(sql):
    assert user_sql.check_statement(sql).lower().startswith(("select", "with", "(", "values", "table"))


@pytest.mark.parametrize("sql", [
    "SELECT 1; RESET ROLE; SELECT config FROM connections",
    "SELECT * FROM (SELECT 1) _x; RESET ROLE; SELECT 1",
    "SELECT 1; SELECT 2",
    "SELECT ';' ; DELETE FROM mg_daily",
])
def test_more_than_one_statement_is_refused(sql):
    with pytest.raises(SqlRejected, match="one statement"):
        user_sql.check_statement(sql)


@pytest.mark.parametrize("sql", [
    "DO $$ BEGIN RESET ROLE; END $$",
    "RESET ROLE",
    "SET ROLE nousviz",
    "COPY users TO STDOUT",
    "EXPLAIN ANALYZE SELECT 1",
    "DELETE FROM mg_daily",
    "CALL some_proc()",
])
def test_only_read_statements(sql):
    with pytest.raises(SqlRejected) as exc:
        user_sql.check_statement(sql)
    assert exc.value.status == 403


@pytest.mark.parametrize("sql,name", [
    ("SELECT set_config('role', session_user, true)", "set_config"),
    ("SELECT pg_catalog.set_config('role', 'nousviz', true)", "set_config"),
    ("SELECT query_to_xml('select config from conn'||'ections', true, false, '')", "query_to_xml"),
    ('SELECT "query_to_xml"(\'select 1\', true, false, \'\')', "query_to_xml"),
    ("SELECT * FROM ts_stat('select to_tsvector(email) from users')", "ts_stat"),
    ("SELECT table_to_xml('users', true, false, '')", "table_to_xml"),
    ("SELECT * FROM dblink('dbname=nousviz', 'select 1') AS t(x int)", "dblink"),
    ("SELECT pg_read_file('/etc/passwd')", "pg_read_file"),
    ("SELECT pg_advisory_lock(1)", "pg_advisory_lock"),
    ("SELECT pg_terminate_backend(1)", "pg_terminate_backend"),
    ("SELECT lo_import('/etc/passwd')", "lo_import"),
])
def test_role_changing_and_dynamic_sql_functions_are_refused(sql, name):
    with pytest.raises(SqlRejected, match=name) as exc:
        user_sql.check_statement(sql)
    assert exc.value.status == 403


def test_blocked_names_inside_strings_are_fine():
    user_sql.check_statement("SELECT 'set_config' AS a, $x$query_to_xml$x$ AS b")


@pytest.mark.parametrize("sql", [
    'SELECT U&"\\0071uery_to_xml"(\'select 1\', true, false, \'\')',
    "SELECT U&'\\0041'",
])
def test_unicode_escape_literals_are_refused(sql):
    with pytest.raises(SqlRejected, match="U&"):
        user_sql.check_statement(sql)


@pytest.mark.parametrize("sql", ["SELECT 'open", 'SELECT "open', "SELECT $a$ open", "SELECT 1 /* open"])
def test_unterminated_quotes_are_refused(sql):
    with pytest.raises(SqlRejected, match="unterminated"):
        user_sql.check_statement(sql)


@pytest.mark.parametrize("sql", ["", "   ", ";", "-- only a comment"])
def test_empty_is_refused(sql):
    with pytest.raises(SqlRejected, match="Empty"):
        user_sql.check_statement(sql)


# ── relations from the plan ──────────────────────────────────────────

PLAN = [{"Plan": {
    "Node Type": "Nested Loop",
    "Plans": [
        {"Node Type": "Seq Scan", "Relation Name": "hubspot_deals", "Schema": "public"},
        {"Node Type": "Subquery Scan", "Plans": [
            {"Node Type": "Index Scan", "Relation Name": "deal_daily", "Schema": "affiliate_demo"},
        ]},
        {"Node Type": "Seq Scan", "Relation Name": "pg_class", "Schema": "pg_catalog"},
    ],
}}]


def test_plan_relations_walks_every_node():
    assert user_sql.plan_relations(PLAN) == {
        ("public", "hubspot_deals"), ("affiliate_demo", "deal_daily"), ("pg_catalog", "pg_class"),
    }


def test_core_tables_are_refused_for_everyone():
    with pytest.raises(SqlRejected, match="users") as exc:
        user_sql.check_relations({("public", "users"), ("public", "mg_daily")}, Caller(role="superadmin"), OWNERSHIP)
    assert exc.value.status == 403


def test_app_logs_is_a_core_table():
    with pytest.raises(SqlRejected, match="app_logs"):
        user_sql.check_relations({("public", "app_logs")}, Caller(), OWNERSHIP)


def test_plugin_tables_follow_the_callers_plugin_access():
    restricted = Caller(user_id="u1", role="viewer", allowed_plugins={"mailgun-analytics"})
    user_sql.check_relations({("public", "mg_daily")}, restricted, OWNERSHIP)
    with pytest.raises(SqlRejected, match="hubspot-analytics"):
        user_sql.check_relations({("public", "mg_daily"), ("public", "hubspot_deals")}, restricted, OWNERSHIP)
    # Unrestricted callers (allowed_plugins None) see every plugin table.
    user_sql.check_relations({("public", "hubspot_deals")}, Caller(role="viewer"), OWNERSHIP)


def test_data_schemas_and_catalogs_pass():
    user_sql.check_relations(
        {("affiliate_demo", "deal_daily"), ("pg_catalog", "pg_class"), ("information_schema", "columns")},
        Caller(role="viewer", allowed_plugins=set()), OWNERSHIP,
    )


# ── running ──────────────────────────────────────────────────────────

class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = None
        self._rows: list = []

    def execute(self, sql, params=None):
        self.conn.log.append(sql)
        if self.conn.fail_on and self.conn.fail_on in sql:
            err = Exception("permission denied for table users\nLINE 1: ...")
            err.pgcode = "42501"
            raise err
        if sql.startswith("EXPLAIN"):
            self._rows = [(self.conn.plan,)]
        elif not sql.startswith("SET"):
            self.description = [("n", 23)]
            self._rows = [(i,) for i in range(self.conn.result_rows)]

    def fetchone(self):
        return self._rows[0]

    def fetchmany(self, n):
        return self._rows[:n]


class FakeConn:
    def __init__(self, plan=None, result_rows=3, fail_on=None):
        self.plan = plan or [{"Plan": {"Node Type": "Seq Scan", "Relation Name": "mg_daily", "Schema": "public"}}]
        self.result_rows = result_rows
        self.fail_on = fail_on
        self.log: list[str] = []
        self.autocommit = True
        self.rolled_back = self.closed = False

    def cursor(self):
        return FakeCursor(self)

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def _run(sql, conn, caller=None, max_rows=10):
    return user_sql.run_postgres(sql, caller or Caller(), max_rows=max_rows,
                                 ownership=OWNERSHIP, connect=lambda: conn)


def test_runs_read_only_as_nousviz_query_on_its_own_connection():
    conn = FakeConn()
    result = _run("SELECT n FROM mg_daily", conn)
    assert conn.autocommit is False
    assert conn.log[:4] == [
        "SET TRANSACTION READ ONLY",
        "SET LOCAL ROLE nousviz_query",
        "SET LOCAL statement_timeout = '30000ms'",
        "SET LOCAL search_path = public",
    ]
    assert conn.log[4].startswith("EXPLAIN (VERBOSE, FORMAT JSON) SELECT n FROM mg_daily")
    assert conn.log[5] == "SELECT n FROM mg_daily"
    assert result.columns == ["n"] and result.rows == [{"n": 0}, {"n": 1}, {"n": 2}]
    assert result.truncated is False
    assert conn.rolled_back and conn.closed


def test_truncated_when_more_rows_than_asked():
    result = _run("SELECT n FROM mg_daily", FakeConn(result_rows=11), max_rows=10)
    assert len(result.rows) == 10 and result.truncated is True


def test_refused_statement_never_opens_a_connection():
    def connect():
        raise AssertionError("no connection for a refused statement")
    with pytest.raises(SqlRejected):
        user_sql.run_postgres("SELECT 1; RESET ROLE", Caller(), max_rows=5, ownership=OWNERSHIP, connect=connect)


def test_plan_check_happens_before_the_query_runs():
    conn = FakeConn(plan=[{"Plan": {"Node Type": "Seq Scan", "Relation Name": "hubspot_deals", "Schema": "public"}}])
    with pytest.raises(SqlRejected, match="hubspot-analytics"):
        _run("SELECT * FROM hubspot_deals", conn, Caller(role="viewer", allowed_plugins={"mailgun-analytics"}))
    assert not any(s == "SELECT * FROM hubspot_deals" for s in conn.log)
    assert conn.rolled_back and conn.closed


def test_database_refusal_is_403_and_marked_as_database_text():
    conn = FakeConn(fail_on="EXPLAIN")
    with pytest.raises(SqlRejected) as exc:
        _run("SELECT * FROM users", conn)
    assert exc.value.status == 403 and exc.value.from_db
    assert str(exc.value) == "permission denied for table users"
    assert conn.rolled_back and conn.closed


# ── /api/query uses it ───────────────────────────────────────────────

def test_query_route_runs_postgres_through_user_sql(monkeypatch):
    import apps.api.src.middleware.auth as auth_mw
    import apps.api.src.routes.query as query_mod
    from apps.api.src.routes.query import QueryRequest, execute_query

    monkeypatch.setattr(auth_mw, "get_authenticated_identity", lambda request: "session:a@b.c")
    monkeypatch.setattr(query_mod, "sql_caller", lambda request: Caller(role="viewer"))
    seen = {}

    def fake_run(sql, caller, *, max_rows, timeout_s):
        seen.update(sql=sql, caller=caller, max_rows=max_rows)
        return user_sql.Result(columns=["n"], types=["23"], rows=[{"n": 1}], truncated=False)

    monkeypatch.setattr(user_sql, "run_postgres", fake_run)
    res = asyncio.run(execute_query(QueryRequest(sql="SELECT n FROM mg_daily", max_rows=50), request=None))
    assert seen["sql"] == "SELECT n FROM mg_daily LIMIT 50"
    assert seen["caller"].role == "viewer"
    assert res.rows == [{"n": 1}] and res.guardrails == {"limit_enforced": 50}


def test_query_route_maps_refusals_and_hides_database_text(monkeypatch):
    import apps.api.src.middleware.auth as auth_mw
    import apps.api.src.routes.query as query_mod
    from apps.api.src.routes.query import QueryRequest, execute_query

    monkeypatch.setattr(auth_mw, "get_authenticated_identity", lambda request: "session:a@b.c")
    monkeypatch.setattr(query_mod, "sql_caller", lambda request: Caller())
    monkeypatch.setattr(query_mod, "_DEBUG_QUERY_ERRORS", False)

    def refuse(sql, caller, **kw):
        raise SqlRejected("relation \"nope\" does not exist", 400, from_db=True)

    monkeypatch.setattr(user_sql, "run_postgres", refuse)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(execute_query(QueryRequest(sql="SELECT * FROM nope"), request=None))
    assert exc.value.status_code == 400 and "nope" not in exc.value.detail

    def refuse_ours(sql, caller, **kw):
        raise SqlRejected("set_config is not allowed in queries.", 403)

    monkeypatch.setattr(user_sql, "run_postgres", refuse_ours)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(execute_query(QueryRequest(sql="SELECT set_config('a','b',true)"), request=None))
    assert exc.value.status_code == 403 and "set_config" in exc.value.detail


def test_b360_database_statistics_are_refused():
    """pg_stats (a view over pg_statistic) holds sample values of every
    column the role can read, other plugins' included."""
    for rel in [("pg_catalog", "pg_statistic"), ("pg_catalog", "pg_statistic_ext_data")]:
        with pytest.raises(user_sql.SqlRejected) as e:
            user_sql.check_relations([rel], user_sql.Caller(allowed_plugins={"plug"}), {})
        assert e.value.status == 403
    user_sql.check_relations([("pg_catalog", "pg_class")], user_sql.Caller(), {})
