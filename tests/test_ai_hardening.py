"""Hardening of the AI layer and of SQL on MySQL / ClickHouse connections:
the SQL guard, shared limits, token races, the pinned metadata fetch,
streaming results, cleanup, exact public paths and the nginx headers. No
database: drivers and connections are faked. Live checks run against a dev
database by hand."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import db, external_sql  # noqa: E402
from apps.api.src.ai import limits, oauth, tokens  # noqa: E402

# ClickHouse's own EXPLAIN AST output (24.x), as captured from a dev server.
AST_URL_JOIN = """SelectWithUnionQuery (children 1)
 ExpressionList (children 1)
  SelectQuery (children 2)
   ExpressionList (children 1)
    Asterisk
   TablesInSelectQuery (children 2)
    TablesInSelectQueryElement (children 1)
     TableExpression (children 1)
      TableIdentifier db.t (alias x)
    TablesInSelectQueryElement (children 2)
     TableExpression (children 1)
      Function url (alias u) (children 1)
       ExpressionList (children 2)
        Literal \\'http://x\\'
"""
AST_NUMBERS = """SelectWithUnionQuery (children 1)
 ExpressionList (children 1)
  SelectQuery (children 2)
   ExpressionList (children 1)
    Function plus (children 1)
     ExpressionList (children 2)
      Identifier number
      Literal UInt64_1
   TablesInSelectQuery (children 1)
    TablesInSelectQueryElement (children 1)
     TableExpression (children 1)
      Function numbers (children 1)
       ExpressionList (children 1)
        Literal UInt64_3
"""
AST_SETTINGS = AST_NUMBERS + "   Set\n"
AST_QUERY_LOG = """SelectWithUnionQuery (children 1)
 ExpressionList (children 1)
  SelectQuery (children 2)
   TablesInSelectQuery (children 1)
    TablesInSelectQueryElement (children 1)
     TableExpression (children 1)
      TableIdentifier system.query_log
"""


# ── The SQL guard ────────────────────────────────────────────────────────

def test_clickhouse_table_functions_that_reach_outside_are_refused():
    with pytest.raises(external_sql.SqlRefused, match=r"url\(\)"):
        external_sql.check_clickhouse_ast(AST_URL_JOIN)
    external_sql.check_clickhouse_ast(AST_NUMBERS)          # numbers() and plain functions are fine
    with pytest.raises(external_sql.SqlRefused, match="SETTINGS"):
        external_sql.check_clickhouse_ast(AST_SETTINGS)
    with pytest.raises(external_sql.SqlRefused, match="system tables"):
        external_sql.check_clickhouse_ast(AST_QUERY_LOG)
    external_sql.check_clickhouse_ast(AST_QUERY_LOG.replace("system.query_log", "system.tables"))
    with pytest.raises(external_sql.SqlRefused, match="Only SELECT"):
        external_sql.check_clickhouse_ast("KillQueryQuery  (children 1)\n")


def test_clickhouse_sql_is_parsed_by_clickhouse_before_it_runs():
    asked = []
    out = external_sql.check("clickhouse", "SELECT number + 1 FROM numbers(3);",
                             explain_ast=lambda sql: asked.append(sql) or AST_NUMBERS)
    assert out == "SELECT number + 1 FROM numbers(3)" and asked == [out]
    with pytest.raises(external_sql.SqlRefused, match="parse checked"):
        external_sql.check("clickhouse", "SELECT 1")


@pytest.mark.parametrize("sql", [
    "SELECT /*+ MAX_EXECUTION_TIME(0) */ 1",
    "SELECT 1 /*!50000 , SLEEP(5) */",
    "SELECT * FROM orders FOR UPDATE",
    "SELECT * FROM orders LOCK IN SHARE MODE",
    "SELECT LOAD_FILE('/etc/passwd')",
    "SELECT 1 INTO OUTFILE '/tmp/x'",
    "SELECT 1 INTO @x",
    "SELECT GET_LOCK('a', 10)",
    "SELECT * FROM `mysql`.`user`",
    "SELECT * FROM performance_schema.threads",
    "SHOW PROCESSLIST",
    "DELETE FROM orders",
    "SELECT 1; SELECT 2",
])
def test_mysql_sql_that_isnt_a_plain_read_is_refused(sql):
    with pytest.raises(external_sql.SqlRefused):
        external_sql.check("mysql", sql)


def test_plain_mysql_reads_pass():
    for sql in ("SELECT channel, SUM(total) AS revenue FROM orders GROUP BY channel",
                "/* report */ WITH t AS (SELECT 1 AS x) SELECT x FROM t",
                "SELECT table_name FROM information_schema.tables",
                "(SELECT 1) UNION (SELECT 2)"):
        external_sql.check("mysql", sql)


def test_quoted_system_tables_are_caught_by_name_too():
    for sql in ('SELECT * FROM "system"."query_log"', "SELECT * FROM `system`.`processes`",
                "SELECT * FROM system . query_log"):
        assert external_sql.SYSTEM_TABLES.search(sql)
    assert not external_sql.SYSTEM_TABLES.search("SELECT name FROM system.tables")


def test_server_paths_are_hidden_from_ai_apps():
    msg = "ClickHouse: Cannot stat file /var/lib/clickhouse/user_files/x.csv: no such file (see https://clickhouse.com/docs/x)"
    out = external_sql.redact_paths(msg)
    assert "/var/lib" not in out and "<path>" in out and "https://clickhouse.com/docs/x" in out


# ── Limits ───────────────────────────────────────────────────────────────

@pytest.mark.real_ai_limits
def test_limits_count_in_this_process_when_the_shared_tables_are_missing(monkeypatch):
    def no_db():
        raise RuntimeError('relation "ai_rate_counts" does not exist')
    monkeypatch.setattr(db, "get_pg_conn", no_db)
    monkeypatch.setattr(limits, "_local_counts", type(limits._local_counts)())
    assert [limits.over_limit("k", 2, 60) for _ in range(3)] == [False, False, True]
    monkeypatch.setattr(limits, "_local_running", {})
    with limits.query_slot("u1", 1):
        with pytest.raises(limits.LimitReached, match="already has 1"):
            with limits.query_slot("u1", 1):
                pass
    with limits.query_slot("u1", 1):     # released after the first ended
        pass


@pytest.mark.real_ai_limits
def test_a_query_slot_is_taken_under_a_lock_and_given_back(monkeypatch):
    ran = []

    class Conn:
        def __init__(self, running):
            self.running = running
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return self
        def execute(self, sql, params=None):
            ran.append(sql.split()[0] + " " + sql.split()[1])
            self.last = sql
        def fetchone(self):
            return (self.running,) if "count(*)" in self.last else ("slot-1",)

    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn(running=0))
    with limits.query_slot("u1", 3):
        pass
    assert ran[0].startswith("SELECT pg_advisory_xact_lock")
    assert any(r.startswith("INSERT INTO") for r in ran) and ran[-1].startswith("DELETE FROM")
    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn(running=3))
    with pytest.raises(limits.LimitReached):
        with limits.query_slot("u1", 3):
            pass


def test_the_client_address_is_the_one_nginx_saw():
    def req(peer, **headers):
        return SimpleNamespace(client=SimpleNamespace(host=peer), headers={k.replace("_", "-"): v for k, v in headers.items()})
    assert limits.client_ip(req("127.0.0.1", **{"x_real_ip": "203.0.113.5"})) == "203.0.113.5"
    # The first X-Forwarded-For entry is what the client sent: never trusted.
    assert limits.client_ip(req("127.0.0.1", **{"x_forwarded_for": "1.2.3.4, 203.0.113.9"})) == "203.0.113.9"
    # Not behind a local proxy: headers are ignored.
    assert limits.client_ip(req("198.51.100.7", **{"x_real_ip": "1.2.3.4"})) == "198.51.100.7"


def test_failed_sign_ins_block_an_address_for_a_while():
    f = limits.Failures(max_failures=2, window_s=60)
    assert not f.blocked("a")
    f.record("a")
    f.record("a")
    assert f.blocked("a") and not f.blocked("b")


# ── Token races ──────────────────────────────────────────────────────────

class _Cur:
    """A cursor that answers by statement, and records them."""
    def __init__(self, answers):
        self.answers, self.ran, self._next = answers, [], None
    def execute(self, sql, params=None):
        self.ran.append(sql)
        self._next = next((v for k, v in self.answers.items() if k in sql), None)
    def fetchone(self):
        return self._next
    def fetchall(self):
        return self._next or []


def test_a_refresh_token_used_twice_at_once_gives_new_tokens_only_once():
    cur = _Cur({"FROM ai_oauth_tokens t JOIN": ("g1", None, False, None, "client-a", ["read"], True, True),
                "UPDATE ai_oauth_tokens SET revoked_at = now(), used_at": None})   # the other request won
    assert tokens.rotate_refresh_token(cur, "nvr_x", "client-a") is None
    assert not any("UPDATE ai_oauth_grants SET revoked_at" in s for s in cur.ran)   # a race, not a copy


def test_a_refresh_token_used_again_later_ends_the_connection():
    cur = _Cur({"FROM ai_oauth_tokens t JOIN": ("g1", "2026-12-01", False, None, "client-a", ["read"], True, True),
                "UPDATE ai_oauth_grants SET revoked_at": ("g1",)})
    assert tokens.rotate_refresh_token(cur, "nvr_x", "client-a") is None
    assert any("UPDATE ai_oauth_grants SET revoked_at" in s for s in cur.ran)


def test_a_code_claimed_by_another_request_is_refused_and_ends_the_connection():
    cur = _Cur({"FROM ai_oauth_codes a JOIN": ("client-a", "u1", "http://127.0.0.1/cb", "x" * 43, ["read"],
                                                False, None, "App", True),
                "UPDATE ai_oauth_codes SET used_at": None,
                "SELECT id::text FROM ai_oauth_grants": [("g1",)]})
    with pytest.raises(oauth.OAuthError, match="already used"):
        oauth.exchange_code(cur, {"code": "c", "client_id": "client-a"})
    assert any("UPDATE ai_oauth_grants SET revoked_at" in s for s in cur.ran)


def test_ids_from_a_request_are_checked_before_being_compared_as_uuid():
    assert tokens.is_uuid("8b0f6c3e-5a0e-4d1f-9a55-1f7c2b7f3b2a")
    assert not tokens.is_uuid("nope") and not tokens.is_uuid(None)


# ── The app metadata fetch connects where it checked ─────────────────────

def test_metadata_fetches_go_to_the_checked_public_address(monkeypatch):
    import socket
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])
    with pytest.raises(oauth.OAuthError, match="public address"):
        oauth._pinned_get("https://app.example/meta.json")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.215.14", 443))])
    seen = {}

    def connect(addr, timeout=None):
        seen["addr"] = addr
        raise OSError("stop here")
    monkeypatch.setattr(socket, "create_connection", connect)
    with pytest.raises(OSError):
        oauth._pinned_get("https://app.example/meta.json")
    assert seen["addr"] == ("93.184.215.14", 443)     # not a second lookup of app.example


# ── Results can't fill the API's memory ──────────────────────────────────

def test_mysql_results_stream_and_stop_at_the_row_limit(monkeypatch):
    import pymysql
    from apps.api.src.query_drivers import MySQLDriver
    log = []

    class Cursor:
        description = [("n", 3)]
        def __init__(self):
            self.connection, self._result = "conn", SimpleNamespace(unbuffered_active=True)
        def execute(self, sql, params=None): log.append(sql)
        def fetchmany(self, n): return [{"n": i} for i in range(n)]

    class Conn:
        def cursor(self, cls=None):
            log.append(cls)
            self.cur = Cursor()
            return self.cur
        def rollback(self): log.append("rollback")
        def close(self): log.append("close")

    conn = Conn()
    monkeypatch.setattr(MySQLDriver, "_connect", lambda self, t: conn)
    cols, types, rows = MySQLDriver({}).run_query("SELECT n FROM big", max_rows=5)
    assert log[0] is pymysql.cursors.SSDictCursor and len(rows) == 5 and cols == ["n"]
    # Rows were left: the connection is closed without reading them (no rollback).
    assert log[-1] == "close" and "rollback" not in log and conn.cur._result.unbuffered_active is False


def test_a_huge_clickhouse_answer_fails_instead_of_filling_memory(monkeypatch):
    import urllib.request
    from apps.api.src import query_drivers as qd

    class Res:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return b"x" * n

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: Res())
    monkeypatch.setattr(qd, "RESULT_MAX_BYTES", 1000)
    with pytest.raises(qd.QueryError, match="over"):
        qd.ClickHouseDriver({"host": "ch"}).run("SELECT * FROM t")


def test_clickhouse_queries_ask_the_server_to_stop_at_the_limits():
    from apps.api.src.query_drivers import ClickHouseDriver
    sent = {}
    d = ClickHouseDriver({"host": "ch"})
    d._send = lambda sql, params, settings, timeout_s: sent.update(settings) or {"meta": [], "data": []}
    d.run("SELECT 1", max_rows=10)
    assert sent["max_result_rows"] == 11 and sent["max_result_bytes"] > 0
    assert sent["cancel_http_readonly_queries_on_client_close"] == 1


# ── Cleanup ──────────────────────────────────────────────────────────────

def test_cleanup_runs_every_step_and_reports_the_failed_ones(monkeypatch):
    ran = []

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def cursor(self): return self
        rowcount = 2
        def execute(self, sql, params=None):
            if "ai_rate_counts" in sql:
                raise RuntimeError("missing table")
            ran.append(sql)

    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    from apps.api.src.ai import housekeeping
    out = housekeeping.cleanup()
    assert out["access_tokens"] == 2 and out["rate_counts"].startswith("error")
    assert out["running_queries"] == 2 and out["codes_and_unused_apps"] == "done"
    assert any("kind = 'refresh' AND revoked_at < now() - interval '90 days'" in s for s in ran)


# ── Public paths and nginx ───────────────────────────────────────────────

def test_mcp_is_public_at_its_exact_path_only():
    from apps.api.src.middleware.auth import is_public_route
    assert is_public_route("/mcp", "POST") and is_public_route("/api/ai/oauth/token", "POST")
    assert not is_public_route("/mcp-settings", "GET") and not is_public_route("/mcp/admin", "POST")
    assert not is_public_route("/api/ai/oauth/tokens", "POST")


@pytest.mark.parametrize("conf", ["infra/nginx.conf", "infra/nginx-ssl.conf"])
def test_nginx_pages_carry_frame_protection_and_ai_endpoints_are_rate_limited(conf):
    text = (REPO / conf).read_text()
    index = text[text.index("location = /index.html"):]
    index = index[:index.index("}")]
    assert "X-Frame-Options $nousviz_x_frame_options" in index
    assert "Content-Security-Policy $nousviz_csp always" in index
    csp = text[text.index("map $request_uri $nousviz_csp"):]
    csp = csp[:csp.index("}")]
    assert "script-src 'self';" in csp and "object-src 'none'" in csp
    assert "frame-ancestors *" in csp            # embed pages stay frameable
    assert "frame-ancestors 'self'" in csp
    mcp = text[text.index("location = /mcp"):]
    assert "limit_req zone=nousviz_ai" in mcp[:mcp.index("}")]
    assert "client_max_body_size 2m;" in mcp[:mcp.index("}")]
    assert "location /api/ai/oauth/" in text


# ── /mcp: request size and its own threads ───────────────────────────────

class _McpRequest:
    def __init__(self, body: bytes, length=None):
        self._body = body
        self.headers = {"authorization": "Bearer nvk_x", "content-length": str(len(body) if length is None else length)}
        self.client = SimpleNamespace(host="127.0.0.1")
        self.state = SimpleNamespace()

    async def body(self):
        return self._body


def _mcp(monkeypatch, req):
    import asyncio
    from apps.api.src.mcp import server
    monkeypatch.setattr(server, "mcp_enabled", lambda: True)
    monkeypatch.setattr(server, "verify_bearer", lambda raw: SimpleNamespace(user={"id": "u1"}))
    return server, asyncio.run(server.mcp_post(req))


def test_mcp_refuses_requests_over_2_mb(monkeypatch):
    big = b'{"jsonrpc":"2.0","id":1,"method":"ping","pad":"' + b"x" * (2 * 1024 * 1024) + b'"}'
    for req in (_McpRequest(big), _McpRequest(big, length=10)):        # by header, and by what arrived
        _, res = _mcp(monkeypatch, req)
        assert res.status_code == 413


def test_tool_calls_run_on_the_mcp_threads(monkeypatch):
    import threading
    from apps.api.src.mcp import server
    seen = []
    monkeypatch.setattr(server, "handle_message", lambda r, m: seen.append(threading.current_thread().name) or {"ok": 1})
    _, res = _mcp(monkeypatch, _McpRequest(b'{"jsonrpc":"2.0","id":1,"method":"ping"}'))
    assert res.status_code == 200 and seen[0].startswith("mcp")
    assert server._POOL._max_workers == server._threads()
