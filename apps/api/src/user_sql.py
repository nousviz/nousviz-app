"""
Running SQL that a person (or an agent acting for one) wrote, on core Postgres.

Every layer here exists because a weaker one was bypassed:

* ``SET LOCAL ROLE nousviz_query`` alone is not a boundary. The session user
  is still the app role, so ``…; RESET ROLE; …`` or
  ``SELECT set_config('role', session_user, true), query_to_xml('…', …)``
  switches back to it and reads any table. A regex over the SQL cannot see
  a table name built at run time (``'conn' || 'ections'``).

So a statement is accepted only when all of these hold:

1. ``check_statement``: exactly one statement (a lexer that knows quotes,
   dollar quoting and comments finds the semicolons), starting with SELECT,
   WITH, VALUES or TABLE, calling none of the functions that change the role
   or session state or run SQL from a string.
2. It runs in a READ ONLY transaction as ``nousviz_query``, on its own
   short-lived connection (nothing it sets can leak into the pool), with a
   statement timeout. ``nousviz_query`` can read plugin tables and data
   schemas outside ``public``, never core tables.
3. ``check_relations``: the tables Postgres will actually read, taken from
   ``EXPLAIN (VERBOSE, FORMAT JSON)`` (views are expanded, quoting and comma
   joins don't matter), are plugin tables the user may access, data-schema
   tables, or the system catalogs. Core tables in ``public`` are refused for
   every role.

Used by ``/api/query``; the MCP layer runs SQL through the same path.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Iterable, Optional

logger = logging.getLogger("nousviz.user_sql")

DEFAULT_TIMEOUT_S = 30

# Schemas readable by anyone who may run SQL: Postgres' own catalogs.
SYSTEM_SCHEMAS = frozenset({"pg_catalog", "information_schema"})

# B360: the planner's statistics (behind the pg_stats views) hold sample
# values of every column of every table the role can read: most common
# values, histogram bounds. Reading them gets around per-user plugin
# access, so no caller may read them.
STATISTICS_TABLES = frozenset({"pg_statistic", "pg_statistic_ext", "pg_statistic_ext_data"})

FIRST_KEYWORDS = frozenset({"select", "with", "values", "table"})

# Functions refused anywhere in the statement (matched as bare or quoted
# identifiers, schema-qualified or not). Three groups:
#  * change the role or a setting: set_config;
#  * run SQL given as a string, which EXPLAIN cannot see into:
#    the *_to_xml family, ts_stat, dblink;
#  * touch the server or leave state on the connection: files, large
#    objects, advisory locks, signalling backends, notifications.
BLOCKED_FUNCTIONS = frozenset({
    "set_config",
    "query_to_xml", "query_to_xml_and_xmlschema", "query_to_xmlschema",
    "cursor_to_xml", "cursor_to_xmlschema",
    "table_to_xml", "table_to_xml_and_xmlschema", "table_to_xmlschema",
    "schema_to_xml", "schema_to_xml_and_xmlschema", "schema_to_xmlschema",
    "database_to_xml", "database_to_xml_and_xmlschema", "database_to_xmlschema",
    "ts_stat",
    "dblink", "dblink_exec", "dblink_open", "dblink_fetch", "dblink_send_query",
    "dblink_connect", "dblink_connect_u",
    "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
    "lo_import", "lo_export", "lo_get", "lo_open", "loread", "lo_creat", "lo_create",
    "pg_advisory_lock", "pg_advisory_lock_shared", "pg_try_advisory_lock",
    "pg_try_advisory_lock_shared",
    "pg_terminate_backend", "pg_cancel_backend", "pg_reload_conf", "pg_rotate_logfile",
    "pg_notify",
})


class SqlRejected(Exception):
    """The SQL was refused before or while running. ``status`` is the HTTP
    status to answer with; the message is safe to show to the caller."""

    def __init__(self, message: str, status: int = 400, *, from_db: bool = False):
        super().__init__(message)
        self.status = status
        # True when the message is Postgres' own error text (syntax error,
        # unknown column, ...). Callers that hide database detail from the
        # client (``NOUSVIZ_DEBUG_QUERY_ERRORS`` off) replace those.
        self.from_db = from_db


# ── Lexer ────────────────────────────────────────────────────────────

@dataclass
class Token:
    kind: str   # word | qident | string | punct
    text: str


_WORD_START = re.compile(r"[A-Za-z_\u0080-￿]")
_WORD = re.compile(r"[A-Za-z0-9_$\u0080-￿]*")
_DOLLAR_TAG = re.compile(r"\$([A-Za-z_\u0080-￿][A-Za-z0-9_\u0080-￿]*)?\$")


def tokenize(sql: str) -> list[Token]:
    """Split Postgres SQL into words, quoted identifiers, strings and
    punctuation, dropping comments and whitespace.

    Follows Postgres' lexical rules for everything that can hide a
    semicolon or an identifier: '…' with '' escapes, E'…' with backslash
    escapes, $tag$…$tag$, "…" with "" escapes, -- comments and nested
    /* */ comments. U& strings and identifiers (unicode escapes) are
    refused: they can spell any name and analytics SQL doesn't need them.
    Unterminated quotes or comments are refused.
    """
    tokens: list[Token] = []
    i, n = 0, len(sql)
    while i < n:
        c = sql[i]
        if c.isspace():
            i += 1
            continue
        if sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if sql.startswith("/*", i):
            depth, i = 1, i + 2
            while i < n and depth:
                if sql.startswith("/*", i):
                    depth, i = depth + 1, i + 2
                elif sql.startswith("*/", i):
                    depth, i = depth - 1, i + 2
                else:
                    i += 1
            if depth:
                raise SqlRejected("The SQL has an unterminated /* comment.")
            continue
        if c in "uU" and sql.startswith("&", i + 1) and i + 2 < n and sql[i + 2] in "'\"":
            raise SqlRejected("U&'…' strings and U&\"…\" identifiers are not accepted here.")
        if c in "eE" and i + 1 < n and sql[i + 1] == "'":
            i = _scan_quoted(sql, i + 1, "'", backslash=True)
            tokens.append(Token("string", ""))
            continue
        if c == "'":
            i = _scan_quoted(sql, i, "'", backslash=False)
            tokens.append(Token("string", ""))
            continue
        if c == '"':
            end = _scan_quoted(sql, i, '"', backslash=False)
            tokens.append(Token("qident", sql[i + 1:end - 1].replace('""', '"')))
            i = end
            continue
        if c == "$":
            m = _DOLLAR_TAG.match(sql, i)
            if m:
                tag = m.group(0)
                close = sql.find(tag, m.end())
                if close < 0:
                    raise SqlRejected("The SQL has an unterminated $-quoted string.")
                tokens.append(Token("string", ""))
                i = close + len(tag)
                continue
            # $1 style parameter or a lone $: punctuation.
            tokens.append(Token("punct", c))
            i += 1
            continue
        if _WORD_START.match(c):
            m = _WORD.match(sql, i + 1)
            end = m.end()
            tokens.append(Token("word", sql[i:end]))
            i = end
            continue
        tokens.append(Token("punct", c))
        i += 1
    return tokens


def _scan_quoted(sql: str, start: int, quote: str, *, backslash: bool) -> int:
    """Index just past the closing quote of the literal opening at `start`."""
    i, n = start + 1, len(sql)
    while i < n:
        ch = sql[i]
        if backslash and ch == "\\":
            i += 2
            continue
        if ch == quote:
            if i + 1 < n and sql[i + 1] == quote:
                i += 2
                continue
            return i + 1
        i += 1
    what = "identifier" if quote == '"' else "string"
    raise SqlRejected(f"The SQL has an unterminated quoted {what}.")


def check_statement(sql: str) -> str:
    """Return the statement without trailing semicolons, or raise SqlRejected."""
    text = (sql or "").strip()
    tokens = tokenize(text)
    while tokens and tokens[-1].kind == "punct" and tokens[-1].text == ";":
        tokens.pop()
    if not tokens:
        raise SqlRejected("Empty query.")
    if any(t.kind == "punct" and t.text == ";" for t in tokens):
        raise SqlRejected("Send one statement at a time.")

    first = next((t for t in tokens if not (t.kind == "punct" and t.text == "(")), None)
    if first is None or first.kind != "word" or first.text.lower() not in FIRST_KEYWORDS:
        raise SqlRejected("Only read queries are accepted: start with SELECT or WITH.", status=403)

    for t in tokens:
        if t.kind in ("word", "qident") and t.text.lower() in BLOCKED_FUNCTIONS:
            raise SqlRejected(f"{t.text} is not allowed in queries.", status=403)

    # Strip the trailing semicolons from the original text too.
    return text.rstrip().rstrip(";").rstrip()


# ── Relations from the plan ──────────────────────────────────────────

def plan_relations(plan: Any) -> set[tuple[str, str]]:
    """Every (schema, table) an EXPLAIN (VERBOSE, FORMAT JSON) plan reads."""
    found: set[tuple[str, str]] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            rel = node.get("Relation Name")
            if rel:
                found.add((node.get("Schema") or "public", rel))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(plan)
    return found


@dataclass
class Caller:
    """Who the SQL runs for. ``allowed_plugins`` None = every plugin.

    ``ai``: an AI app acting for the user (B359). The SQL runs as
    nousviz_ai, whose grants leave out what plugins hide from AI, and may
    read only plugin tables: no system catalogs, no data schemas."""
    user_id: Optional[str] = None
    role: Optional[str] = None
    allowed_plugins: Optional[set[str]] = field(default=None)
    ai: bool = False

    @property
    def db_role(self) -> str:
        return "nousviz_ai" if self.ai else "nousviz_query"


def check_relations(relations: Iterable[tuple[str, str]], caller: Caller,
                    ownership: dict[str, str]) -> None:
    """Refuse core tables for everyone and plugin tables the caller can't access."""
    core: set[str] = set()
    denied_plugins: set[str] = set()
    for schema, table in relations:
        if schema == "pg_catalog" and table in STATISTICS_TABLES:
            raise SqlRejected("Database statistics (pg_stats) can't be queried here.", status=403)
        if caller.ai and schema != "public":
            raise SqlRejected("AI apps can query plugin tables only, not system or other schemas.",
                              status=403)
        if schema in SYSTEM_SCHEMAS:
            continue
        if schema != "public":
            continue  # data schema: readable by nousviz_query by design
        owner = ownership.get(table) or ownership.get(table.lower())
        if not owner:
            core.add(table)
            continue
        if caller.allowed_plugins is not None and owner not in caller.allowed_plugins:
            denied_plugins.add(owner)
    if core:
        raise SqlRejected(
            "Internal application tables can't be queried here: " + ", ".join(sorted(core)),
            status=403,
        )
    if denied_plugins:
        raise SqlRejected(
            "Query references plugin tables you do not have access to: "
            + ", ".join(sorted(denied_plugins)),
            status=403,
        )


# ── Running ──────────────────────────────────────────────────────────

@dataclass
class Result:
    columns: list[str]
    types: list[str]
    rows: list  # dicts, or lists with rows_as_lists
    truncated: bool


def _jsonable(val: Any) -> Any:
    if hasattr(val, "isoformat"):
        return val.isoformat()
    if isinstance(val, (bytes, memoryview)):
        return str(val)
    if isinstance(val, Decimal):
        return float(val)
    return val


def run_postgres(sql: str, caller: Caller, *, max_rows: int,
                 timeout_s: int = DEFAULT_TIMEOUT_S, ownership: Optional[dict[str, str]] = None,
                 connect=None, params: Optional[dict] = None, rows_as_lists: bool = False) -> Result:
    """Check and run one read query on core Postgres for `caller`.

    `connect` returns a new psycopg2 connection (tests pass a fake); the
    default opens one with core's .env settings. The connection is closed
    afterwards and its transaction always rolled back.

    `params` binds %(name)s placeholders (SQL that NousViz built; SQL a
    person wrote is run without, so its % signs stay as written).
    `rows_as_lists` returns each row as a list in column order, keeping
    columns that share a name.
    """
    stmt = check_statement(sql)
    if ownership is None:
        from . import catalog
        ownership = catalog._build_plugin_ownership_map()
    if connect is None:
        from .query_drivers import PostgresDriver
        connect = PostgresDriver()._connect

    conn = connect()
    try:
        conn.autocommit = False
        cur = conn.cursor()
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(f"SET LOCAL ROLE {caller.db_role}")
        cur.execute(f"SET LOCAL statement_timeout = '{int(timeout_s) * 1000}ms'")
        cur.execute("SET LOCAL search_path = public")
        try:
            cur.execute("EXPLAIN (VERBOSE, FORMAT JSON) " + stmt, params)
            plan = cur.fetchone()[0]
        except Exception as e:  # noqa: BLE001 — syntax / permission errors
            raise _db_error(e) from None
        check_relations(plan_relations(plan), caller, ownership)
        try:
            cur.execute(stmt, params)
        except Exception as e:  # noqa: BLE001
            raise _db_error(e) from None
        columns = [d[0] for d in cur.description] if cur.description else []
        types = [str(d[1]) for d in cur.description] if cur.description else []
        fetched = cur.fetchmany(max_rows + 1)
        truncated = len(fetched) > max_rows
        if rows_as_lists:
            rows = [[_jsonable(v) for v in r] for r in fetched[:max_rows]]
        else:
            rows = [{c: _jsonable(v) for c, v in zip(columns, r)} for r in fetched[:max_rows]]
        return Result(columns=columns, types=types, rows=rows, truncated=truncated)
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()


def _db_error(e: Exception) -> SqlRejected:
    """A Postgres error as SqlRejected: its first line (no LINE/caret
    context), 403 for insufficient privilege, 400 otherwise."""
    message = (str(e).strip().splitlines() or ["Query failed."])[0]
    status = 403 if getattr(e, "pgcode", None) == "42501" else 400
    return SqlRejected(message, status, from_db=True)
