"""
/api/query — SQL query proxy (Postgres)

Accepts SQL queries from the frontend and returns JSON results.
Includes guardrails to prevent slow queries, excessive data, and writes.
"""

import os
import re
import logging
import time

import yaml
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..db import get_pg_conn
from ..rbac import requires, register_route

# When true, verbose Postgres error detail is returned to the client. Off by default
# so error messages don't leak table/column/constraint names to query callers.
_DEBUG_QUERY_ERRORS = os.environ.get("NOUSVIZ_DEBUG_QUERY_ERRORS", "false").lower() == "true"

# Installed plugin manifests (per-plugin table ownership, B305.1).
_PLUGINS_DIR = Path(__file__).resolve().parents[4] / "plugins" / "installed"

def _get_plugin_tables(plugin_id: str) -> set[str]:
    """Tables declared by a specific plugin — used for per-plugin access boundaries."""
    tables = set()
    manifest = _PLUGINS_DIR / plugin_id / "plugin.yaml"
    if manifest.exists():
        try:
            data = yaml.safe_load(manifest.read_text())
            for db in (data.get("databases") or {}).values():
                for t in (db.get("tables") or []):
                    tables.add(t.lower())
        except Exception:
            pass
    return tables


logger = logging.getLogger("nousviz.api.query")


def _registered_capabilities_cache() -> set[str]:
    """Check registered capabilities from installed utility plugins."""
    caps = set()
    if _PLUGINS_DIR.exists():
        for manifest in _PLUGINS_DIR.glob("*/plugin.yaml"):
            try:
                data = yaml.safe_load(manifest.read_text())
                if data.get("type") == "utility":
                    for c in (data.get("provides") or []):
                        caps.add(c)
            except Exception:
                pass
    return caps


def _clickhouse_request(cfg: dict, sql: str):
    """Build the ClickHouse HTTP request for a read-only query.

    B338: GET, because ClickHouse runs every GET request read-only
    (readonly=2) whatever the account's grants. We don't add a readonly
    setting ourselves: an account already set to readonly=1 rejects any
    setting change. Credentials go in headers, never the URL, so they stay
    out of proxy logs and system.query_log.
    """
    import urllib.parse
    import urllib.request
    host = cfg.get("host", "localhost")
    port = cfg.get("port", 8123)
    params = {"query": sql + " FORMAT JSON"}
    if cfg.get("database"):
        params["database"] = cfg["database"]
    headers = {}
    if cfg.get("user"):
        headers["X-ClickHouse-User"] = cfg["user"]
    if cfg.get("password"):
        headers["X-ClickHouse-Key"] = cfg["password"]
    url = f"http://{host}:{port}/?{urllib.parse.urlencode(params)}"
    return urllib.request.Request(url, headers=headers, method="GET")


def _pick_connection(cur, engine: str, connection_id: str | None):
    """(config, id) of the connection to run on: the one asked for, or the
    engine's default, or, with no default, its oldest active connection
    (as alerts and the query drivers choose)."""
    if connection_id:
        cur.execute("SELECT config, id::text, is_active FROM connections WHERE id::text = %s AND type = %s",
                    (str(connection_id), engine))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, f"No such {engine} connection.")
        if row[2] is False:
            raise HTTPException(409, "That connection is turned off. Turn it on on the Connections page.")
        return row[0], row[1]
    cur.execute(
        "SELECT config, id::text FROM connections WHERE type = %s AND is_active IS NOT FALSE "
        "ORDER BY is_default DESC, created_at LIMIT 1",
        (engine,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(503, f"No {engine} connection configured. Add one on the Connections page.")
    return row[0], row[1]


async def _query_external(engine: str, sql: str, max_rows: int, user: dict | None = None,
                          connection_id: str | None = None) -> "QueryResponse":
    """Route query to an external database (ClickHouse, MySQL) via named connections.

    Callers must have applied the auth gate and guardrails first (B338).
    B358: non-admins need a grant for the connection (connection_grants).
    `connection_id` picks one of several connections of the engine; without
    it the engine's default (or oldest) connection is used."""
    import json as _json
    with get_pg_conn() as conn:
        row = _pick_connection(conn.cursor(), engine, connection_id)
    from ..ai.policy import can_query_connection
    if not can_query_connection(user, row[1]):
        raise HTTPException(403, f"You don't have access to the {engine} connection. Ask an admin to grant it "
                                 "on the Connections page.")

    from ..connection_secrets import reveal_config
    cfg = reveal_config(row[0] if isinstance(row[0], dict) else _json.loads(row[0]))

    if engine == "clickhouse":
        import urllib.error
        import urllib.request
        try:
            start = time.time()
            res = urllib.request.urlopen(_clickhouse_request(cfg, sql), timeout=QUERY_TIMEOUT_SEC)
            data = _json.loads(res.read())
            elapsed = (time.time() - start) * 1000
            from ..query_drivers import clickhouse_rows
            rows = clickhouse_rows(data)[:max_rows]
            columns = [m["name"] for m in data.get("meta", [])]
            types = [m["type"] for m in data.get("meta", [])]
            return QueryResponse(
                columns=columns, types=types, rows=rows,
                row_count=len(rows), truncated=len(rows) >= max_rows,
                elapsed_ms=round(elapsed, 2), db_engine=engine,
            )
        except urllib.error.HTTPError as e:
            detail = e.read().decode()[:500]
            raise HTTPException(400, f"ClickHouse error: {detail}")

    elif engine == "mysql":
        try:
            import pymysql
        except ImportError:
            raise HTTPException(503, "pymysql not installed. Run: pip install pymysql")
        start = time.time()
        c = pymysql.connect(
            host=cfg.get("host", "localhost"),
            port=int(cfg.get("port", 3306)),
            user=cfg.get("user", ""),
            password=cfg.get("password", ""),
            database=cfg.get("database", ""),
            connect_timeout=5,
            read_timeout=QUERY_TIMEOUT_SEC,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            cur = c.cursor()
            # B338: the server, not our regex, refuses writes.
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute(sql)
            rows = cur.fetchmany(max_rows)
            columns = [d[0] for d in cur.description] if cur.description else []
            types = [str(d[1]) for d in cur.description] if cur.description else []
            c.rollback()
        finally:
            c.close()
        elapsed = (time.time() - start) * 1000
        from ..query_drivers import _jsonable
        return QueryResponse(
            columns=columns, types=types,
            # Decimals and dates as JSON numbers and ISO text, as the drivers do.
            rows=[{k: _jsonable(v) for k, v in r.items()} for r in rows],
            row_count=len(rows), truncated=len(rows) >= max_rows,
            elapsed_ms=round(elapsed, 2), db_engine=engine,
        )

    raise HTTPException(400, f"Engine {engine} not implemented")

router = APIRouter(tags=["query"])

# B228: register the query endpoint (silent-leak fix).
register_route("POST", "/api/query", "query.run")
register_route("GET", "/api/query/connections", "query.run")

# ── Guardrails ────────────────────────────────────────────────────────

MAX_ROWS = 10_000           # Hard limit on rows returned
MAX_RESPONSE_ROWS = 10_000  # Same as MAX_ROWS for now
QUERY_TIMEOUT_SEC = 30      # Query timeout in seconds
MAX_EXPORT_ROWS = 100_000   # For explicit export queries
DEFAULT_LIMIT = 1_000       # Applied when no LIMIT in query

# Block destructive statements
BLOCKED_PATTERNS = re.compile(
    r"\b(DROP|TRUNCATE|ALTER|DELETE|INSERT|UPDATE|CREATE|ATTACH|DETACH|RENAME|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

# Postgres-only: block access to internal application tables regardless of operation
# Tables that hold secrets (connection passwords, encrypted credentials, deploy
# keys, invite / reset / OAuth tokens, admin sessions) are blocked too: /api/query
# is open to the lowest role, so any of these would be readable by a viewer.
SENSITIVE_PG_TABLES = (
    "users", "user_sessions", "user_activity", "api_keys", "alert_rules",
    "connections", "credentials", "credential_audit_log", "credential_usage_daily",
    "deploy_keys", "oauth_flows", "user_invites", "password_reset_tokens",
    "plugin_admin_sessions",
)
PG_BLOCKED_TABLES = re.compile(
    r"\b(" + "|".join(SENSITIVE_PG_TABLES) + r")\b",
    re.IGNORECASE,
)

# B338: ClickHouse / MySQL internals (accounts, grants, query history, server
# state). Schema browsing (tables, columns, databases) stays allowed.
EXTERNAL_BLOCKED_TABLES = re.compile(
    r"\b(?:system\s*\.\s*(?!(?:tables|columns|databases)\b)\w+"
    r"|mysql\s*\.\s*\w+|performance_schema\s*\.\s*\w+|sys\s*\.\s*\w+)",
    re.IGNORECASE,
)

# Detect if query already has a LIMIT
LIMIT_PATTERN = re.compile(r"\bLIMIT\s+\d+", re.IGNORECASE)


class QueryRequest(BaseModel):
    sql: str
    database: str | None = None
    db_engine: str | None = None  # "postgres" (default), "clickhouse", "mysql"
    max_rows: int | None = None  # Client can request a specific limit (up to MAX_ROWS)
    # B358: which ClickHouse / MySQL connection to run on, when an engine has
    # several. Omitted: the engine's default, else its oldest connection.
    connection_id: str | None = None


class QueryResponse(BaseModel):
    columns: list[str]
    types: list[str]
    rows: list[dict]
    row_count: int
    total_rows_available: int | None = None
    truncated: bool = False
    elapsed_ms: float
    db_engine: str = "postgres"
    guardrails: dict | None = None


class QueryConnection(BaseModel):
    id: str
    name: str
    engine: str  # "mysql" or "clickhouse"


class QueryConnectionsResponse(BaseModel):
    connections: list[QueryConnection]


def _enforce_limit(sql: str, max_rows: int) -> str:
    """Add LIMIT to queries that don't have one, or cap existing limits."""
    if LIMIT_PATTERN.search(sql):
        # Query has a LIMIT — check if it's too high
        def cap_limit(match: re.Match) -> str:
            existing = int(re.search(r"\d+", match.group()).group())
            return f"LIMIT {min(existing, max_rows)}"
        return LIMIT_PATTERN.sub(cap_limit, sql)
    else:
        # No LIMIT — add one
        return f"{sql} LIMIT {max_rows}"


@router.post("/query", response_model=QueryResponse, operation_id="query.execute")
async def execute_query(
    req: QueryRequest,
    request: Request,
    _: None = Depends(requires("query.run")),
):
    """Execute a read-only SQL query against the specified engine."""
    # Engine routing — default to postgres
    engine = (req.db_engine or "postgres").lower()
    if engine not in ("postgres", "clickhouse", "mysql"):
        raise HTTPException(400, f"Unknown db_engine: {engine}. Use postgres, clickhouse, or mysql.")

    # S101: validate the token, don't just check header presence (a fake
    # `X-Session-Token: garbage` must not count as signed in).
    from ..middleware.auth import get_authenticated_identity
    is_authenticated = get_authenticated_identity(request) is not None

    # B338 closed this for ClickHouse and MySQL; B351 closes it for every
    # engine. /api/query is no longer a public route, so the auth middleware
    # already answers 401. This check keeps the handler safe on its own, e.g.
    # if the route is ever made public again by hand.
    if not is_authenticated:
        raise HTTPException(
            status_code=401,
            detail="Sign in to see this data.",
        )

    sql = req.sql.strip().rstrip(";")

    if not sql:
        raise HTTPException(status_code=400, detail="Empty query")

    # Block writes
    if BLOCKED_PATTERNS.search(sql):
        raise HTTPException(
            status_code=403,
            detail="Write operations are not allowed through the query API",
        )

    if engine != "postgres":
        if EXTERNAL_BLOCKED_TABLES.search(sql):
            raise HTTPException(
                status_code=403,
                detail=f"Access to {engine} system tables is not permitted through the query API",
            )
        # Check if the capability is registered
        if engine not in _registered_capabilities_cache():
            raise HTTPException(503, f"{engine} is not installed. Install the {engine.title()} utility plugin first.")
        requested_max = min(max(req.max_rows or MAX_ROWS, 1), MAX_ROWS)
        # Route to the appropriate connection
        try:
            return await _query_external(engine, _enforce_limit(sql, requested_max), requested_max,
                                         user=_query_user(request), connection_id=req.connection_id)
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"{engine} query failed: {e}")
            raise HTTPException(400, f"Query failed on {engine}. Check server logs.")

    # Postgres: user_sql checks the statement, runs it read-only as
    # nousviz_query on its own connection, and checks the tables the plan
    # reads (core tables refused for everyone; plugin tables per the
    # caller's B305 plugin access). Replaces the FROM/JOIN regex, which
    # quoted names and comma joins got past, and the role-less path for
    # signed-in callers, which ran as the app role.
    requested_max = min(max(req.max_rows or MAX_ROWS, 1), MAX_ROWS)
    safe_sql = _enforce_limit(sql, requested_max)
    guardrails_applied = {}
    if safe_sql != sql:
        guardrails_applied["limit_enforced"] = requested_max

    if PG_BLOCKED_TABLES.search(sql):
        raise HTTPException(
            status_code=403,
            detail="Access to internal application tables is not permitted through the query API",
        )

    from .. import user_sql
    caller = sql_caller(request)
    start_time = time.time()
    try:
        result = user_sql.run_postgres(safe_sql, caller, max_rows=requested_max,
                                       timeout_s=QUERY_TIMEOUT_SEC)
    except user_sql.SqlRejected as e:
        if e.from_db:
            logger.info(f"Postgres query refused by the database: {e}")
            detail = str(e) if _DEBUG_QUERY_ERRORS else "Query failed. See server logs for details."
            raise HTTPException(status_code=e.status, detail=detail)
        raise HTTPException(status_code=e.status, detail=str(e))
    except Exception as e:
        logger.error(f"Postgres query failed: {e}", exc_info=True)
        detail = str(e) if _DEBUG_QUERY_ERRORS else "Query failed. See server logs for details."
        raise HTTPException(status_code=400, detail=detail)

    elapsed = (time.time() - start_time) * 1000
    if elapsed > 5000:
        guardrails_applied["slow_query_ms"] = round(elapsed, 1)
    return QueryResponse(
        columns=result.columns,
        types=result.types,
        rows=result.rows,
        row_count=len(result.rows),
        truncated=result.truncated or len(result.rows) >= requested_max,
        elapsed_ms=round(elapsed, 2),
        guardrails=guardrails_applied or None,
    )


@router.get("/query/connections", response_model=QueryConnectionsResponse,
            operation_id="query.connections")
async def list_query_connections(
    request: Request,
    _: None = Depends(requires("query.run")),
):
    """The ClickHouse and MySQL connections the caller may run SQL on.

    Admins see every active connection; everyone else sees the ones granted
    to them or their role. Connections of an engine whose utility plugin
    isn't installed are left out, because /api/query would refuse them."""
    user = _query_user(request)
    if not user:
        return {"connections": []}
    from ..ai.policy import queryable_connections
    installed = _registered_capabilities_cache()
    return {"connections": [c for c in queryable_connections(user) if c["engine"] in installed]}


def _query_user(request: Request) -> dict | None:
    """The signed-in user, or a stand-in admin when AUTH_REQUIRED is off
    (local development, where every route is open)."""
    from .auth import get_me
    try:
        return get_me(request)
    except HTTPException:
        import os
        if os.environ.get("AUTH_REQUIRED", "false").lower() in ("true", "1", "yes"):
            return None
        return {"id": None, "role": "superadmin"}


def sql_caller(request: Request):
    """The user a query runs for, with their B305 plugin allowlist.

    No signed-in user (AUTH_REQUIRED=false in local development) means no
    plugin restriction; core tables stay refused either way."""
    from .. import user_sql
    from .auth import get_me
    from ..rbac import allowed_plugin_slugs_for_user, is_per_user_filter_enabled
    try:
        user = get_me(request)
    except HTTPException:
        return user_sql.Caller()
    allowed = None
    if is_per_user_filter_enabled():
        allowed = allowed_plugin_slugs_for_user(str(user.get("id") or ""), user.get("role") or "")
    return user_sql.Caller(user_id=user.get("id"), role=user.get("role"), allowed_plugins=allowed)
