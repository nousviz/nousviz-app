"""Read-only helpers that run against a live database: data tests, sample
values and insights (P233 additions 2 and 4, and P221's ``run_insights``).

The SDK opens no connection. Each helper takes what the caller already has:
a ``run(sql) -> rows`` callable (any engine), or a DB-API connection
wrapped with ``dbapi_runner``. Nothing here writes, and nothing raises: a
failed test or query is reported in the result.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Iterable

from ._files import PluginFiles, load, text_of

Runner = Callable[[str], Iterable[Any]]
SAMPLE_LIMIT = 20
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _files(plugin: str | Path | PluginFiles) -> PluginFiles:
    return plugin if isinstance(plugin, PluginFiles) else load(plugin)


def dbapi_runner(conn: Any, timeout: str = "10s") -> Runner:
    """A ``run(sql)`` for a psycopg2-style connection: each query in its own
    read-only transaction with a statement timeout, rolled back after."""
    def run(sql: str) -> list[Any]:
        cur = conn.cursor()
        try:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(f"SET LOCAL statement_timeout = '{timeout}'")
            cur.execute(sql)
            return list(cur.fetchall())
        finally:
            try:
                conn.rollback()
            except Exception:  # noqa: BLE001
                pass
    return run


def _first(rows: Iterable[Any]) -> Any:
    for row in rows:
        if isinstance(row, dict):
            return next(iter(row.values()), None)
        if isinstance(row, (list, tuple)):
            return row[0] if row else None
        return row
    return None


def data_test_queries(table: str, tests: dict[str, Any], from_sql: str | None = None) -> list[dict[str, str]]:
    """One query per test, each counting the rows that break it (0 = pass).
    A test naming anything but plain identifiers gets ``sql: ""`` and an
    ``error``, and is never run.

    ``from_sql`` is what to read from when the bare table name is not
    enough, for example a ClickHouse table in the plugin's own database
    (``my_db.my_table FINAL``). The caller builds and quotes it; the test
    is still reported under ``table``."""
    out: list[dict[str, str]] = []
    name, table = table, from_sql or table

    def add(test: str, cols: list[Any], sql: str) -> None:
        ok = _IDENT.match(name or "") and all(isinstance(c, str) and _IDENT.match(c) for c in cols)
        out.append({"test": test, "table": name, "sql": sql if ok else "",
                    "error": "" if ok else "names must be plain identifiers"})

    for col in tests.get("not_negative") or []:
        add(f"not_negative:{col}", [col], f"SELECT count(*) FROM {table} WHERE {col} < 0")
    unique = tests.get("unique") or []
    if unique:
        cols = ", ".join(map(str, unique))
        add(f"unique:{','.join(map(str, unique))}", list(unique),
            f"SELECT count(*) FROM (SELECT 1 FROM {table} GROUP BY {cols} HAVING count(*) > 1) d")
    se = tests.get("sum_equals") or {}
    if isinstance(se, dict) and se.get("total") and se.get("parts"):
        parts = " + ".join(f"coalesce({p}, 0)" for p in se["parts"])
        tol = float(se.get("tolerance", 0.01))
        add(f"sum_equals:{se['total']}", [se["total"], *se["parts"]],
            f"SELECT count(*) FROM {table} WHERE abs(coalesce({se['total']}, 0) - ({parts})) > {tol}")
    for col, bounds in (tests.get("between") or {}).items() if isinstance(tests.get("between"), dict) else []:
        if isinstance(bounds, list) and len(bounds) >= 2 and all(isinstance(b, (int, float)) for b in bounds[:2]):
            add(f"between:{col}", [col],
                f"SELECT count(*) FROM {table} WHERE {col} < {bounds[0]} OR {col} > {bounds[1]}")
    return out


def run_data_tests(plugin: str | Path | PluginFiles, run: Runner, db: str | None = None,
                   from_sql: Callable[[str], str | None] | None = None) -> list[dict[str, Any]]:
    """Run every table's ``tests:`` from semantics.yaml. Never raises.

    Returns one entry per test: ``{table, test, passed, failing_rows, error}``.
    ``passed`` is None when the test could not run. A failing test is a
    warning for the sync log and the data guide, never a reason to stop a
    sync. ``db`` limits the run to tables of one database. ``from_sql``
    maps a table name to what to read from (see ``data_test_queries``); a
    table it raises on is reported as not run."""
    results: list[dict[str, Any]] = []
    for table, t in _files(plugin).sem_tables().items():
        if db and t.get("db") != db:
            continue
        tests = t.get("tests")
        if not isinstance(tests, dict):
            continue
        source, located = None, ""
        if from_sql is not None and _IDENT.match(table):
            try:
                source = from_sql(table)
            except Exception as e:  # noqa: BLE001 — a table that can't be found is a result, not a crash
                located = type(e).__name__
        for q in data_test_queries(table, tests, source):
            if located:
                results.append({"table": table, "test": q["test"], "passed": None, "failing_rows": None,
                                "error": q["error"] or located})
                continue
            entry: dict[str, Any] = {"table": table, "test": q["test"], "passed": None,
                                     "failing_rows": None, "error": q["error"]}
            if q["sql"]:
                try:
                    bad = int(_first(run(q["sql"])) or 0)
                    entry.update(passed=bad == 0, failing_rows=bad)
                except Exception as e:  # noqa: BLE001 — a test never fails its caller
                    entry["error"] = type(e).__name__
            results.append(entry)
    return results


def collect_sample_values(plugin: str | Path | PluginFiles, run: Runner, db: str | None = None,
                          limit: int = SAMPLE_LIMIT) -> dict[str, dict[str, list[str]]]:
    """Up to ``limit`` distinct values of each categorical column, so agents
    filter on values that exist (``GB``, not ``United Kingdom``).

    A column is sampled when it is text (unit ``text`` or none), is not
    marked sensitive, and has at most ``limit`` distinct values. The result
    is returned to the caller, which keeps it in the install's catalog; this
    function writes nothing, and values never belong in a plugin's repo."""
    files = _files(plugin)
    sensitive = files.sensitive_columns()
    out: dict[str, dict[str, list[str]]] = {}
    for table, t in files.sem_tables().items():
        if (db and t.get("db") != db) or not _IDENT.match(table):
            continue
        for col in files.created.get(table, []):
            entry = files.column_entry(table, col)
            if not _IDENT.match(col) or not text_of(entry):
                continue
            if entry.get("sensitive") or col in sensitive or f"{table}.{col}" in sensitive:
                continue
            if str(entry.get("unit") or "text") != "text":
                continue
            try:
                rows = list(run(f"SELECT {col} FROM {table} WHERE {col} IS NOT NULL "
                                f"GROUP BY {col} ORDER BY count(*) DESC LIMIT {int(limit) + 1}"))
            except Exception:  # noqa: BLE001 — sampling is best effort
                continue
            if 0 < len(rows) <= limit:   # more than `limit` distinct values: not categorical
                out.setdefault(table, {})[col] = [str(_first([r]))[:80] for r in rows]
    return out


def run_insights(plugin: str | Path | PluginFiles, run: Runner) -> list[dict[str, Any]]:
    """Run insights.yaml's queries the way core does: read-only, one at a
    time. A failing query reports its error class on its own entry; the
    others still run."""
    out = []
    for q in _files(plugin).insights.get("queries") or []:
        if not isinstance(q, dict):
            continue
        entry: dict[str, Any] = {"id": q.get("id", ""), "label": q.get("label", ""),
                                 "description": text_of(q.get("description")),
                                 "severity": q.get("severity", "info"), "rows": [], "error": None}
        try:
            entry["rows"] = list(run(q["sql"]))
        except Exception as e:  # noqa: BLE001 — one card fails, not the page
            entry["error"] = type(e).__name__
        out.append(entry)
    return out
