"""
Semantic index — what every installed plugin says about its data (P233 G).

A plugin sees only itself. Three jobs need one place that sees every
installed plugin: answering across plugins, access control, and one
consistent view for people and agents. That place is this index.

The plugin's files stay the only source. For each installed plugin, core
calls ``nousviz_sdk.semantics.inventory(plugin_dir)`` and keeps the result
in memory: tables and columns with their descriptions, certified metrics,
golden questions with verdicts, the 100-point score and the gaps. Nothing
is copied into core's database.

An entry is rebuilt when one of the files the SDK reads for that plugin
changes, appears or goes away (the mtime check ``catalog.py`` uses for the
ownership map, per plugin). A plugin update replaces the plugin's files, so
its new descriptions, questions and score show on the next request,
without a restart. Each install scores the plugin version it has, with the
SDK its core ships; ``scored_with`` carries that SDK version.

A plugin with none of the files gets an entry with a score of 0 and no
questions. Nothing here raises: a plugin whose files can't be read gets an
empty entry with ``error`` set.

``run_checks`` is the only function that touches data, and only when
asked ("Test now"): it runs the plugin's read-only data tests and compares
the described columns with the live ones. It stores nothing.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("nousviz.semantic_index")

TEST_TIMEOUT_S = 30

_lock = threading.Lock()
# slug -> (plugin dir, fingerprint, inventory)
_entries: dict[str, tuple[str, tuple, dict[str, Any]]] = {}
_builds = 0
_hits = 0


def _sdk():
    from nousviz_sdk import semantics   # late: the API starts without the SDK (P205)

    return semantics


def _plugin_dir(slug: str) -> Optional[Path]:
    # Late import to avoid a circular import: routes.plugins imports catalog.
    from .routes import plugins as plugins_module

    return plugins_module._find_plugin_dir(slug, installed_only=True)


def installed_slugs() -> list[str]:
    from .routes import plugins as plugins_module

    try:
        return sorted(plugins_module._installed_slugs())
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"semantic index: could not list installed plugins — {exc}")
        return []


def _fingerprint(root: Path) -> tuple:
    """(path, mtime, size) of every file the SDK reads for this plugin.
    A file that appears or goes away changes the tuple too."""
    out = []
    try:
        paths = _sdk().source_files(root)
    except Exception:  # noqa: BLE001
        paths = [root / "plugin.yaml"]
    for path in paths:
        try:
            st = path.stat()
        except OSError:
            continue
        out.append((str(path), st.st_mtime_ns, st.st_size))
    return tuple(out)


def _empty(slug: str, error: str) -> dict[str, Any]:
    return {
        "schema_version": 1, "scored_with": "unknown",
        "plugin": {"name": slug, "version": "", "display_name": slug},
        "tier": None, "answer_standard": [], "datasets": [], "metrics": [], "questions": [],
        "coverage": {}, "context": {"purpose": "", "rules": {}, "glossary": {}, "not_in_this_data": [], "units": {}},
        "score": {"plugin": slug, "version": "", "total": 0, "areas": {}, "items": [], "scored_with": "unknown"},
        "gaps": [], "problems": [], "error": error,
    }


def invalidate(slug: Optional[str] = None) -> None:
    """Drop one plugin's entry, or all of them. Tests use it; the mtime
    check makes it unnecessary after an install, update or uninstall."""
    with _lock:
        if slug is None:
            _entries.clear()
        else:
            _entries.pop(slug, None)


def stats() -> dict[str, int]:
    """``{"builds": N, "hits": M, "entries": K}`` since process start."""
    return {"builds": _builds, "hits": _hits, "entries": len(_entries)}


def get(slug: str) -> Optional[dict[str, Any]]:
    """Everything an installed plugin says about its data, or None when the
    plugin isn't installed. The returned object is shared: don't change it."""
    global _builds, _hits
    root = _plugin_dir(slug)
    if root is None:
        with _lock:
            _entries.pop(slug, None)
        return None
    mark = _fingerprint(root)
    with _lock:
        cached = _entries.get(slug)
        if cached and cached[0] == str(root) and cached[1] == mark:
            _hits += 1
            return cached[2]
    try:
        entry = _sdk().inventory(root)
    except Exception as exc:  # noqa: BLE001 — a plugin's files never break the catalog
        logger.warning(f"semantic index: could not read {slug} — {type(exc).__name__}: {exc}")
        entry = _empty(slug, type(exc).__name__)
    with _lock:
        _entries[slug] = (str(root), mark, entry)
        _builds += 1
    return entry


def summary(slug: str) -> Optional[dict[str, Any]]:
    """The short form for lists and cards: score by area and counts."""
    entry = get(slug)
    if entry is None:
        return None
    columns = [c for d in entry["datasets"] for c in d.get("columns") or []]
    score = entry["score"]
    return {
        "id": slug,
        "display_name": entry["plugin"].get("display_name") or slug,
        "version": entry["plugin"].get("version") or "",
        "score": score.get("total", 0),
        "areas": score.get("areas") or {},
        "scored_with": entry.get("scored_with") or "unknown",
        "tier": entry.get("tier"),
        "tables": len(entry["datasets"]),
        "columns": len(columns),
        "columns_described": sum(1 for c in columns if c.get("description")),
        "metrics": len(entry["metrics"]),
        "questions": len(entry["questions"]),
        "coverage": entry.get("coverage") or {},
        "errors": sum(1 for p in entry.get("problems") or [] if p.get("level") == "error"),
    }


def dataset(slug: str, table: str) -> Optional[dict[str, Any]]:
    """One table's entry from the plugin's files, or None."""
    entry = get(slug)
    if entry is None:
        return None
    return next((d for d in entry["datasets"] if d.get("name") == table), None)


def describe_table(slug: str, table: dict[str, Any]) -> dict[str, Any]:
    """A discovered table (``CatalogTable.to_dict()``) with the meaning the
    plugin's files give it: label, description, grain, freshness, and each
    column's description, unit and shared dimension. Fields the plugin
    doesn't state are left out."""
    d = dataset(slug, table.get("name", ""))
    if not d:
        return table
    out = dict(table)
    for key in ("label", "description", "grain", "semantic_type", "freshness", "freshness_note"):
        if d.get(key):
            out[key] = d[key]
    by_name = {c.get("name"): c for c in d.get("columns") or []}
    cols = []
    for col in table.get("columns") or []:
        col = dict(col)
        meaning = by_name.get(col.get("name")) or {}
        for key in ("description", "unit", "dimension", "sensitive"):
            if meaning.get(key):
                col[key] = meaning[key]
        cols.append(col)
    out["columns"] = cols
    return out


# ── Test now: on demand, read-only ───────────────────────────────────


def _first_value(rows: list[dict]) -> Any:
    return next(iter(rows[0].values()), None) if rows else None


def run_checks(slug: str) -> Optional[dict[str, Any]]:
    """Run the plugin's data tests and compare its described columns with
    the live ones. Read-only on every engine (``query_drivers``), one
    query at a time, each with a timeout. Stores nothing.

    Returns None when the plugin isn't installed. A test that can't run is
    reported with ``passed: null`` and the reason; nothing raises."""
    root = _plugin_dir(slug)
    if root is None:
        return None
    from . import query_drivers as qd

    sem = _sdk()
    files = sem.load(root)
    datasets = files.datasets()
    sem_tables = files.sem_tables()
    declared = set(files.declared_tables())

    # A table's engine: where plugin.yaml (or a module) declares it, else
    # what its description says, else Postgres.
    declared_on: dict[str, str] = {}
    for doc in [files.manifest, *files.modules.values()]:
        dbs = doc.get("databases") if isinstance(doc, dict) else None
        for engine, spec in (dbs.items() if isinstance(dbs, dict) else []):
            for t in ((spec or {}).get("tables") or []) if isinstance(spec, dict) else []:
                name = t if isinstance(t, str) else (t or {}).get("name")
                if name:
                    declared_on.setdefault(name, str(engine))

    def engine_of(table: str) -> str:
        return str(declared_on.get(table) or (datasets.get(table) or {}).get("db")
                   or (sem_tables.get(table) or {}).get("db") or "postgres")

    drivers: dict[str, Any] = {}
    engines: dict[str, str] = {}

    def driver(engine: str):
        if engine not in drivers:
            try:
                drivers[engine] = qd.get_driver(engine)
                engines[engine] = "ok"
            except Exception as exc:  # noqa: BLE001
                drivers[engine] = None
                engines[engine] = str(exc)[:200]
        return drivers[engine]

    refs: dict[str, Any] = {}

    def locate(table: str):
        if table not in refs:
            drv = driver(engine_of(table))
            if drv is None:
                raise qd.ConnectionMissing(engines[engine_of(table)])
            refs[table] = drv.locate(table, (datasets.get(table) or {}).get("database") or None)
        return refs[table]

    # The SDK asks where to read each table from just before it runs that
    # table's tests, so `current` is the driver those tests run on.
    current: dict[str, Any] = {"driver": None, "engine": ""}

    def from_sql(table: str) -> str:
        current.update(driver=None, engine=engine_of(table))
        if table not in declared:
            raise PermissionError("not a table this plugin declares")
        ref = locate(table)
        current["driver"] = driver(current["engine"])
        d = qd.dialect_for(current["engine"])
        return d.from_clause(d.table(ref.database, ref.name), ref.needs_final)

    def run(sql: str) -> list[Any]:
        rows = current["driver"].run(sql, timeout_s=TEST_TIMEOUT_S, max_rows=1, sandbox_role=True)
        return [_first_value(rows)]

    tests = sem.run_data_tests(files, run, from_sql=from_sql)
    for result in tests:
        result["db"] = engine_of(result["table"])
        if result["error"] == "ConnectionMissing":
            result["error"] = engines.get(result["db"]) or "no connection"
        elif result["error"] == "PermissionError":
            result["error"] = "not a table this plugin declares"
        elif result["error"] == "QueryError":
            result["error"] = ("the query failed: check that the test's columns exist"
                               if result["table"] in refs else "table not found")

    # Drift: described columns against the live ones, per table we can find.
    live: dict[str, list[str]] = {}
    unreachable: list[str] = []
    for table in sorted(declared):
        try:
            ref = locate(table)
            live[table] = [c.name for c in driver(engine_of(table)).columns(ref)]
        except qd.ConnectionMissing:
            unreachable.append(table)
        except Exception:  # noqa: BLE001 — not found: drift reports it as a missing table
            pass
    drift = sem.drift(files, live)
    drift["missing_tables"] = [t for t in drift["missing_tables"] if t not in unreachable]
    drift.pop("undeclared_tables", None)   # only declared tables are looked up

    return {
        "plugin_id": slug,
        "ran_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engines": engines,
        "tests": tests,
        "passed": sum(1 for t in tests if t["passed"] is True),
        "failed": sum(1 for t in tests if t["passed"] is False),
        "not_run": sum(1 for t in tests if t["passed"] is None),
        "drift": drift,
        "not_checked": unreachable,
    }
