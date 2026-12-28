"""B359: what the MCP data tools read, for one AI request.

A source is "nousviz" (plugin tables in core Postgres) or one of the MySQL /
ClickHouse connections picked for the person's AI. Everything here starts
from the request's AI principal, never from tool arguments:

* plugin tables: only plugins the AI may use (``data_access(request)``),
  minus tables a plugin hides from AI. SQL runs through user_sql as the
  ``nousviz_ai`` role, whose grants also leave out hidden columns, so
  Postgres refuses them however the SQL is written;
* connections: only those picked for the person's AI that they may query
  (connection grants), read-only on the engine itself (query_drivers).

Results are shaped for an AI's context window: rows as lists under one
column list, long text cut, and a size budget, with a note saying so.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from fastapi import Request

logger = logging.getLogger("nousviz.mcp")

NOUSVIZ_SOURCE = "nousviz"
DEFAULT_ROWS = 100
MAX_ROWS = 1000
QUERY_TIMEOUT_S = 30
CELL_CHARS = 500           # longer text values are cut
RESULT_CHARS = 60_000      # about 15k tokens: rows past this are left out
MAX_TABLES_LISTED = 500


@dataclass(frozen=True)
class ToolOutput:
    """A tool result whose text for the AI differs from its structured
    content (which apps hand to their MCP App page, not to the AI)."""
    text: str
    structured: dict


class ToolError(Exception):
    """A tool failure the AI should read and act on (shown as the result)."""


# ── Who is asking ────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Scope:
    user: dict
    client_name: str
    plugins: frozenset[str]          # plugins this AI may read
    connections: dict[str, dict]     # id -> {id, name, engine}


def scope_for(request: Request) -> Scope:
    from ..ai.policy import ai_connections_for_user
    from ..rbac.plugin_visibility import data_access
    principal = request.state.ai_principal
    access = data_access(request)
    return Scope(
        user=principal.user,
        client_name=principal.client_name or "",
        plugins=frozenset(access.allowed_plugins or ()),
        connections={c["id"]: c for c in ai_connections_for_user(principal.user)},
    )


@dataclass(frozen=True)
class Source:
    engine: str                       # postgres | mysql | clickhouse
    name: str
    connection_id: Optional[str] = None

    @property
    def is_nousviz(self) -> bool:
        return self.connection_id is None


def resolve_source(scope: Scope, source: Optional[str]) -> Source:
    """"nousviz" (default), or a connection's id or exact name."""
    value = (source or NOUSVIZ_SOURCE).strip()
    if value.lower() == NOUSVIZ_SOURCE:
        return Source(engine="postgres", name="NousViz plugin data")
    conn = scope.connections.get(value) or next(
        (c for c in scope.connections.values() if c["name"].lower() == value.lower()), None)
    if conn is None:
        raise ToolError(f"Unknown source {value!r}. Use \"nousviz\" for plugin data, or the id of a "
                        "connection listed by nousviz_whoami.")
    return Source(engine=conn["engine"], name=conn["name"], connection_id=conn["id"])


# ── Plugin tables ────────────────────────────────────────────────────────

def _plugin_info(slug: str) -> tuple[str, dict[str, dict], Any]:
    """(display name, {dataset name: dataset}, AI policy) of a plugin."""
    from ..ai.policy import installed_manifest, parse_ai_block
    manifest = installed_manifest(slug) or {}
    datasets = {d["name"]: d for d in manifest.get("datasets") or []
                if isinstance(d, dict) and isinstance(d.get("name"), str)}
    return manifest.get("display_name") or slug, datasets, parse_ai_block(manifest.get("ai"))


def plugin_tables(scope: Scope) -> list[dict]:
    """[{plugin, plugin_name, table, dataset, rows, columns, hidden}] for the
    plugins this AI may read, minus tables hidden from AI."""
    from .. import catalog
    out = []
    for slug in sorted(scope.plugins):
        plugin_name, datasets, policy = _plugin_info(slug)
        if not policy.allowed:
            continue
        for t in catalog.list_tables_for_plugin(slug):
            if t.name in policy.exclude_tables:
                continue
            out.append({
                "plugin": slug, "plugin_name": plugin_name, "table": t.name,
                "dataset": datasets.get(t.name) or {}, "rows": t.row_count_estimate,
                "columns": [(c.name, c.data_type) for c in t.columns],
                "hidden": policy.exclude_columns.get(t.name, frozenset()),
            })
    return out


def find_plugin_table(scope: Scope, name: str) -> dict:
    wanted = (name or "").strip().removeprefix("public.").strip('"')
    for t in plugin_tables(scope):
        if t["table"] == wanted:
            return t
    raise ToolError(f"No table {name!r} among the plugin tables this AI may read. "
                    "nousviz_list_tables lists them.")


def visible_columns(table: dict) -> list[tuple[str, str]]:
    return [(c, typ) for c, typ in table["columns"] if c not in table["hidden"]]


# ── Connection tables ────────────────────────────────────────────────────

def _driver(source: Source):
    from ..query_drivers import QueryError, get_driver
    try:
        return get_driver(source.engine, connection_id=source.connection_id)
    except QueryError as e:
        raise ToolError(str(e)) from None


def _split_name(name: str) -> tuple[Optional[str], str]:
    parts = [p.strip('`"') for p in (name or "").strip().split(".", 1)]
    return (parts[0], parts[1]) if len(parts) == 2 else (None, parts[0])


def connection_tables(source: Source) -> list[str]:
    from ..query_drivers import QueryError
    try:
        return _driver(source).list_tables(limit=MAX_TABLES_LISTED + 1)
    except QueryError as e:
        raise ToolError(str(e)) from None


def connection_table(source: Source, name: str):
    """(TableRef, [(column, type)]) of a table of a connection."""
    from ..query_drivers import QueryError
    database, table = _split_name(name)
    driver = _driver(source)
    try:
        ref = driver.locate(table, database)
        return ref, [(c.name, c.type) for c in driver.columns(ref)]
    except QueryError as e:
        raise ToolError(str(e)) from None


# ── Running SQL ──────────────────────────────────────────────────────────

@dataclass
class Rows:
    columns: list[str]
    rows: list[list]
    truncated: bool


def run_sql(scope: Scope, source: Source, sql: str, *, max_rows: int,
            params: Optional[dict] = None, period: Optional[str] = None) -> Rows:
    """Run one read query for this AI on `source`, at most `max_rows` rows.
    Dashboard date placeholders ({{date_from}}, {{date_to}}) are filled for
    `period`, the default period when None (date_filter.py)."""
    from ..ai.limits import LimitReached, query_slot
    from .. import date_filter
    sql = date_filter.apply(sql, period)
    max_rows = max(1, min(int(max_rows), MAX_ROWS))
    try:
        with query_slot(str(scope.user.get("id") or "")):
            if source.is_nousviz:
                return _run_nousviz(scope, sql, max_rows, params)
            return _run_connection(scope, source, sql, max_rows, params)
    except LimitReached as e:
        raise ToolError(str(e)) from None


def _run_nousviz(scope: Scope, sql: str, max_rows: int, params: Optional[dict]) -> Rows:
    from .. import user_sql
    caller = user_sql.Caller(user_id=str(scope.user.get("id") or ""), role=scope.user.get("role"),
                             allowed_plugins=set(scope.plugins), ai=True)
    try:
        result = user_sql.run_postgres(sql, caller, max_rows=max_rows, timeout_s=QUERY_TIMEOUT_S,
                                       params=params, rows_as_lists=True)
    except user_sql.SqlRejected as e:
        message = str(e)
        if 'role "nousviz_ai" does not exist' in message:
            raise ToolError("AI queries on NousViz data aren't set up on this server yet: an admin "
                            "needs to apply migration 088_ai_query_role.sql.") from None
        if e.from_db and e.status == 403:
            raise ToolError(f"{message}. The query reads a table or column hidden from AI or not "
                            "picked for this person; nousviz_describe_table lists the columns "
                            "you can use.") from None
        raise ToolError(message) from None
    return Rows(result.columns, result.rows, result.truncated)


def _run_connection(scope: Scope, source: Source, sql: str, max_rows: int,
                    params: Optional[dict]) -> Rows:
    from .. import external_sql
    from ..ai.policy import can_query_connection
    from ..query_drivers import QueryError
    from ..routes.query import _registered_capabilities_cache
    if source.engine not in _registered_capabilities_cache():
        raise ToolError(f"{source.engine} isn't installed on this server.")
    # Picked for this AI at sign-in time is not enough: the grant may be gone.
    if not can_query_connection(scope.user, source.connection_id or ""):
        raise ToolError(f"This person may no longer query {source.name}.")
    driver = _driver(source)
    try:
        explain = getattr(driver, "explain_ast", None)
        stmt = external_sql.check(source.engine, sql,
                                  explain_ast=(lambda q: explain(q, params)) if explain else None)
        found = driver.run(stmt, params, timeout_s=QUERY_TIMEOUT_S, max_rows=max_rows + 1)
    except external_sql.SqlRefused as e:
        raise ToolError(str(e)) from None
    except QueryError as e:
        raise ToolError(external_sql.redact_paths(str(e))) from None
    columns = list(found[0].keys()) if found else []
    rows = [[r.get(c) for c in columns] for r in found[:max_rows]]
    return Rows(columns, rows, len(found) > max_rows)


# ── Shaping results for an AI ────────────────────────────────────────────

def _cut(value: Any) -> tuple[Any, bool]:
    if isinstance(value, str) and len(value) > CELL_CHARS:
        return value[:CELL_CHARS] + "…", True
    if isinstance(value, (dict, list)):
        text = json.dumps(value, default=str, ensure_ascii=False)
        if len(text) > CELL_CHARS:
            return text[:CELL_CHARS] + "…", True
    return value, False


def shape(result: Rows, **extra: Any) -> dict:
    """{columns, rows, row_count, [truncated, note]} within RESULT_CHARS."""
    cut_cells = False
    rows: list[list] = []
    size = 0
    over_budget = False
    for row in result.rows:
        cells = []
        for v in row:
            v, was_cut = _cut(v)
            cut_cells |= was_cut
            cells.append(v)
        size += len(json.dumps(cells, default=str, ensure_ascii=False)) + 1
        if size > RESULT_CHARS and rows:
            over_budget = True
            break
        rows.append(cells)
    out: dict[str, Any] = {**extra, "columns": result.columns, "rows": rows, "row_count": len(rows)}
    notes = []
    if result.truncated or over_budget:
        out["truncated"] = True
        notes.append(f"Only the first {len(rows)} rows are shown. Aggregate in SQL (GROUP BY, "
                     "LIMIT) instead of reading every row.")
    if cut_cells:
        notes.append(f"Text longer than {CELL_CHARS} characters is cut (…).")
    if notes:
        out["note"] = " ".join(notes)
    return out


# ── Dates for comparisons ────────────────────────────────────────────────

def parse_day(value: Any, what: str) -> date:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        raise ToolError(f"{what} must be a date like 2026-12-01, not {value!r}.") from None


def periods(current: dict, previous: Optional[dict]) -> tuple[tuple[date, date], tuple[date, date]]:
    """Inclusive (from, to) days of both periods. Without `previous`, the
    same number of days just before `current`."""
    if not isinstance(current, dict):
        raise ToolError("current must be {\"from\": \"YYYY-MM-DD\", \"to\": \"YYYY-MM-DD\"}.")
    c_from, c_to = parse_day(current.get("from"), "current.from"), parse_day(current.get("to"), "current.to")
    if c_to < c_from:
        raise ToolError("current.to is before current.from.")
    if previous:
        if not isinstance(previous, dict):
            raise ToolError("previous must be {\"from\": \"YYYY-MM-DD\", \"to\": \"YYYY-MM-DD\"}.")
        p_from, p_to = parse_day(previous.get("from"), "previous.from"), parse_day(previous.get("to"), "previous.to")
        if p_to < p_from:
            raise ToolError("previous.to is before previous.from.")
    else:
        days = (c_to - c_from).days + 1
        p_to = c_from - timedelta(days=1)
        p_from = p_to - timedelta(days=days - 1)
    return (c_from, c_to), (p_from, p_to)
