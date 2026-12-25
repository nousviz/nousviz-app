"""Checks on SQL a person or an AI app wrote for a MySQL or ClickHouse
connection, before it runs (/api/query and the MCP data tools).

The connection's database user should be read-only; these checks hold
even when it isn't:

* both engines: one read statement (SELECT, WITH, VALUES, TABLE, DESCRIBE,
  EXPLAIN), no write keywords, no system tables;
* MySQL: no optimizer hints or versioned comments (``/*+ … */`` can lift
  the time limit, ``/*! … */`` runs what is inside), no file reads or
  writes, no locking reads (``FOR UPDATE`` holds row locks on the source
  database for the query's duration);
* ClickHouse: ClickHouse parses the query itself (``EXPLAIN AST``, which
  runs nothing), and the parse must be a plain SELECT whose table
  functions are only the harmless ones (``numbers``, ``values``, …),
  with no SETTINGS clause (it would lift NousViz's row and time limits)
  and no system tables. ``url()``, ``file()``, ``remote()``, ``s3()``,
  ``mysql()`` and the like would let SQL reach other servers and send
  data out, so they are refused. Reading ClickHouse's own parse means
  quoting, comments or spelling can't hide a name.
"""
from __future__ import annotations

import re
from typing import Callable, Optional

# Matched on the raw text, strings included: a value spelling one of these
# is refused too, which is safer than trusting a lexer to find strings.
WRITE_KEYWORDS = re.compile(
    r"\b(DROP|TRUNCATE|ALTER|DELETE|INSERT|UPDATE|CREATE|ATTACH|DETACH|RENAME|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

# System databases; `system.tables`, `system.columns` and
# `system.databases` stay readable, the table picker uses them. The quotes
# are optional so that "system"."query_log" and `mysql`.`user` match too.
_Q = r"[`\"]?"
SYSTEM_TABLES = re.compile(
    rf"{_Q}\b(?:system{_Q}\s*\.\s*{_Q}(?!(?:tables|columns|databases)\b)\w+"
    rf"|mysql{_Q}\s*\.\s*{_Q}\w+|performance_schema{_Q}\s*\.\s*{_Q}\w+|sys{_Q}\s*\.\s*{_Q}\w+)",
    re.IGNORECASE,
)

MYSQL_REFUSED = re.compile(
    r"/\*[+!]"                                   # optimizer hints, versioned comments
    r"|\bINTO\s+(?:OUTFILE|DUMPFILE|@)"          # writing files or variables
    r"|\bLOAD_FILE\s*\("
    r"|\bFOR\s+(?:UPDATE|SHARE)\b|\bLOCK\s+IN\s+SHARE\s+MODE\b"
    r"|\b(?:GET_LOCK|RELEASE_LOCK|RELEASE_ALL_LOCKS)\s*\(",
    re.IGNORECASE,
)

FIRST_WORDS = frozenset({"select", "with", "values", "table", "describe", "desc", "explain"})
_LEADING = re.compile(r"\A(?:\s+|--[^\n]*(?:\n|\Z)|#[^\n]*(?:\n|\Z)|/\*.*?\*/|\()*", re.DOTALL)

# ClickHouse table functions that read nothing outside the query.
CLICKHOUSE_TABLE_FUNCTIONS = frozenset({
    "numbers", "numbers_mt", "zeros", "zeros_mt", "values", "generate_series", "generateseries", "view",
})
# Scalar functions refused anywhere: file('…') reads a server file.
CLICKHOUSE_FUNCTIONS = frozenset({"file"})
CLICKHOUSE_SYSTEM_READABLE = frozenset({"tables", "columns", "databases"})
_CH_ROOTS = ("SelectWithUnionQuery", "SelectIntersectExceptQuery")
_AST_LINE = re.compile(r"^( *)(\S+)(?: (\S+))?")


class SqlRefused(Exception):
    """The SQL may not run; the message is for the person or the AI."""


def _first_word(sql: str) -> str:
    rest = sql[_LEADING.match(sql).end():]
    m = re.match(r"[A-Za-z_]+", rest)
    return m.group(0).lower() if m else ""


def check(engine: str, sql: str, *, explain_ast: Optional[Callable[[str], str]] = None) -> str:
    """The statement to run (trailing semicolons removed), or SqlRefused.
    For ClickHouse, `explain_ast(sql)` returns ClickHouse's EXPLAIN AST text."""
    stmt = (sql or "").strip().rstrip(";").rstrip()
    if not stmt:
        raise SqlRefused("Empty query.")
    if ";" in stmt:
        # Both servers refuse a second statement on their own; this doesn't
        # rely on it. A ; inside a quoted value is refused too.
        raise SqlRefused("Send one statement at a time, without ; inside it.")
    if _first_word(stmt) not in FIRST_WORDS:
        raise SqlRefused("Only read queries are accepted: start with SELECT or WITH.")
    if WRITE_KEYWORDS.search(stmt):
        raise SqlRefused("Only read queries are accepted.")
    if SYSTEM_TABLES.search(stmt):
        raise SqlRefused(f"{engine} system tables can't be queried.")
    if engine == "mysql":
        if MYSQL_REFUSED.search(stmt):
            raise SqlRefused("Optimizer hints, /*! */ comments, file access, INTO variables and locking "
                             "reads (FOR UPDATE, FOR SHARE) aren't accepted.")
    elif engine == "clickhouse":
        if explain_ast is None:
            raise SqlRefused("ClickHouse queries need their parse checked first.")
        check_clickhouse_ast(explain_ast(stmt))
    return stmt


def check_clickhouse_ast(ast: str) -> None:
    """Refuse a parse (EXPLAIN AST text) that isn't a plain read."""
    lines = [line for line in ast.splitlines() if line.strip()]
    if not lines:
        raise SqlRefused("ClickHouse couldn't parse the query.")
    root = _AST_LINE.match(lines[0]).group(2)
    if root not in _CH_ROOTS:
        raise SqlRefused("Only SELECT queries are accepted on ClickHouse.")
    parents: list[tuple[int, str]] = []
    for line in lines:
        m = _AST_LINE.match(line)
        depth, node, name = len(m.group(1)), m.group(2), (m.group(3) or "")
        while parents and parents[-1][0] >= depth:
            parents.pop()
        parent = parents[-1][1] if parents else ""
        if node == "Set":
            raise SqlRefused("SETTINGS clauses aren't accepted: NousViz sets the limits.")
        if node == "Function":
            fn = name.lower()
            if parent == "TableExpression" and fn not in CLICKHOUSE_TABLE_FUNCTIONS:
                raise SqlRefused(f"The table function {name}() isn't accepted: it reads outside this database. "
                                 "Query tables of the connection instead.")
            if fn in CLICKHOUSE_FUNCTIONS:
                raise SqlRefused(f"{name}() isn't accepted.")
        if node in ("TableIdentifier", "Identifier") and "." in name:
            database, table = name.split(".", 1)
            if database.lower() == "system" and table.lower() not in CLICKHOUSE_SYSTEM_READABLE:
                raise SqlRefused("ClickHouse system tables can't be queried.")
        parents.append((depth, node))


_PATH = re.compile(r"(?<![\w:/])/(?:[\w.@+-]+/)+[\w.@+-]*")


def redact_paths(message: str) -> str:
    """Server file paths in a database error, replaced (AI apps get these)."""
    return _PATH.sub("<path>", message)
