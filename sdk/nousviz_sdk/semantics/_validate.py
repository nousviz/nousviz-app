"""validate(): every problem in a plugin's description files, with a fix (P233)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import _schema
from ._files import SHARED_DIMENSIONS, UNIT_TEXT, PluginFiles, load, resolve_data, text_of

ERROR, WARNING = "error", "warning"

# Words in a metric's SQL expression that are not column names.
_SQL_WORDS = {
    "and", "or", "not", "null", "is", "in", "like", "ilike", "between", "case", "when", "then", "else", "end",
    "as", "distinct", "true", "false", "filter", "where", "over", "partition", "by", "order", "asc", "desc",
    "interval", "current_date", "current_timestamp", "date", "day", "week", "month", "quarter", "year",
    "float", "float4", "float8", "float32", "float64", "double", "precision", "numeric", "decimal", "real",
    "int", "integer", "bigint", "smallint", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32",
    "uint64", "text", "varchar", "string", "boolean", "bool", "timestamp", "datetime", "nullable",
}


def _problem(level: str, file: str, path: str, message: str, fix: str = "") -> dict[str, Any]:
    return {"level": level, "file": file, "path": path, "message": message, "fix": fix}


def sql_identifiers(sql: str) -> list[str]:
    """Bare names in a SQL expression that should be columns: not string
    contents, function names, casts, keywords or numbers. Words that are both
    SQL words and plausible column names (``date``, ``day``, ``text`` …) are
    left out, so they are never reported as missing by mistake."""
    text = re.sub(r"'(?:[^']|'')*'", " ", sql)          # string literals
    text = re.sub(r"::\s*[\w ]+?(?=[\s),]|$)", " ", text)   # Postgres casts
    out: list[str] = []
    tokens = list(re.finditer(r"[A-Za-z_][A-Za-z0-9_]*", text))
    for i, m in enumerate(tokens):
        word = m.group(0)
        if text[m.end():].lstrip().startswith("("):     # a function call
            continue
        if word.lower() in _SQL_WORDS:
            continue
        if i and tokens[i - 1].group(0).lower() == "as":   # CAST(x AS type), or an alias
            continue
        if word not in out:
            out.append(word)
    return out


def _schema_problems(doc: Any, name: str, file: str, level: str = ERROR) -> list[dict[str, Any]]:
    return [_problem(level, file, path, message, f"see the {name} schema: nousviz_sdk/schemas/{name}.schema.json")
            for path, message in _schema.check(doc, _schema.schema(name))]


def question_problems(files: PluginFiles) -> list[dict[str, Any]]:
    """Problems in evals/questions.yaml (the rules ``assert_questions_valid`` enforces)."""
    f = "evals/questions.yaml"
    if f not in files.present:
        return []
    out = _schema_problems(files.evals, "questions", f)
    for p in out:   # which question a format problem belongs to
        m = re.match(r"questions\[(\d+)\]", p["path"])
        if m:
            p["index"] = int(m.group(1))
    metrics = files.metrics()
    seen: set[str] = set()
    for i, q in enumerate(files.questions()):
        mark = len(out)
        _one_question(files, f, i, q, seen, metrics, out)
        for p in out[mark:]:
            p["index"] = i
    return out


def _one_question(files: PluginFiles, f: str, i: int, q: dict[str, Any], seen: set[str],
                  metrics: dict[str, Any], out: list[dict[str, Any]]) -> None:
    qid = str(q.get("id") or f"#{i + 1}")
    where = f"questions[{qid}]"
    if qid in seen:
        out.append(_problem(ERROR, f, where, f"id {qid!r} is used twice", "give every question its own id"))
    seen.add(qid)
    verdict = q.get("verdict")
    if verdict in ("partly", "other_data") and not str(q.get("missing") or "").strip():
        out.append(_problem(ERROR, f, f"{where}.missing", f"verdict {verdict} needs `missing`",
                            "say which data isn't here"))
    named = q.get("metric")
    for code in [named] if isinstance(named, str) else (named or []):
        if str(code) not in metrics:
            out.append(_problem(ERROR, f, f"{where}.metric", f"no metric {code!r}",
                                "use an id from metrics.yaml (or semantics.yaml metrics:)"))
    data = q.get("data")
    if not isinstance(data, list):
        return
    if verdict in ("answerable", "partly") and not data:
        out.append(_problem(ERROR, f, f"{where}.data", f"verdict {verdict} needs at least one `data` entry",
                            "list the table.column entries the answer reads"))
    if verdict == "planned":   # a planned question may name data that isn't built yet
        return
    for entry, table, column in resolve_data(files, data):
        if table is None or table not in files.known_tables():
            out.append(_problem(ERROR, f, f"{where}.data", f"{entry!r}: no table {table or entry!r}",
                                "name a table from plugin.yaml databases: or semantics.yaml tables:"))
        elif column and not files.column_known(table, column):
            out.append(_problem(ERROR, f, f"{where}.data", f"{entry!r}: {table} has no column {column!r}",
                                "use a column a migration creates, or one semantics.yaml describes"))


def metric_problems(files: PluginFiles) -> list[dict[str, Any]]:
    out: list[dict[str, str]] = []
    f = "metrics.yaml"
    if f in files.present:
        out += _schema_problems(files.metrics_file, "metrics", f)
        seen: set[str] = set()
        for m in files.metrics_file.get("metrics") or []:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            mid, table = str(m["id"]), m.get("table")
            where = f"metrics[{mid}]"
            if mid in seen:
                out.append(_problem(ERROR, f, where, f"id {mid!r} is used twice", "give every metric its own id"))
            seen.add(mid)
            if not isinstance(table, str) or not isinstance(m.get("sql"), str):
                continue
            if table not in files.known_tables():
                out.append(_problem(ERROR, f, f"{where}.table", f"no table {table!r}",
                                    "name a table from plugin.yaml databases:"))
                continue
            for name in sql_identifiers(m["sql"]):
                if not files.column_known(table, name):
                    out.append(_problem(ERROR, f, f"{where}.sql", f"{table} has no column {name!r}",
                                        "the expression may only use columns of its table"))
            for name in m.get("grain") or []:
                if isinstance(name, str) and not files.column_known(table, name):
                    out.append(_problem(ERROR, f, f"{where}.grain", f"{table} has no column {name!r}",
                                        "group only by columns of the metric's table"))
            if m.get("unit") and m["unit"] not in UNIT_TEXT:
                out.append(_problem(WARNING, f, f"{where}.unit", f"unit {m['unit']!r} is not in the SDK's list",
                                    f"one of: {', '.join(UNIT_TEXT)}"))
    legacy = [k for k, m in files.metrics().items() if m.get("_legacy")]
    if legacy:
        out.append(_problem(
            WARNING, "semantics.yaml", "metrics",
            f"{len(legacy)} metric(s) are defined in semantics.yaml; that location is deprecated",
            "move them to metrics.yaml with one SQL expression each (read from both for one more release)"))
    return out


def semantics_problems(files: PluginFiles) -> list[dict[str, Any]]:
    f = "semantics.yaml"
    out: list[dict[str, str]] = []
    if f in files.present:
        out += _schema_problems(files.semantics, "semantics", f)
    sem_tables = files.sem_tables()
    prefix = f"{files.name}:"

    def check_entry(where: str, entry: Any) -> None:
        if not isinstance(entry, dict):
            return
        dim = entry.get("dimension")
        if dim and dim not in SHARED_DIMENSIONS and not str(dim).startswith(prefix):
            out.append(_problem(ERROR, f, f"{where}.dimension", f"unknown dimension {dim!r}",
                                f"use one of {', '.join(SHARED_DIMENSIONS)}, or your own as {prefix}<name>"))
        unit = entry.get("unit")
        if unit and unit not in UNIT_TEXT:
            out.append(_problem(WARNING, f, f"{where}.unit", f"unit {unit!r} is not in the SDK's list",
                                f"one of: {', '.join(UNIT_TEXT)}"))

    for col, entry in (files.semantics.get("columns") or {}).items():
        check_entry(f"columns.{col}", entry)
    for table, t in sem_tables.items():
        for col, entry in (t.get("columns") or {}).items():
            check_entry(f"tables.{table}.columns.{col}", entry)
            if table in files.created and col not in files.created[table]:
                out.append(_problem(WARNING, f, f"tables.{table}.columns.{col}",
                                    f"{table}.{col} is described but no migration creates it",
                                    "remove the description, or add the column"))
        tests = t.get("tests") if isinstance(t.get("tests"), dict) else {}
        named: list[str] = list(tests.get("not_negative") or []) + list(tests.get("unique") or [])
        se = tests.get("sum_equals") if isinstance(tests.get("sum_equals"), dict) else {}
        named += [se.get("total")] + list(se.get("parts") or []) if se else []
        named += list((tests.get("between") or {}).keys()) if isinstance(tests.get("between"), dict) else []
        for col in named:
            if isinstance(col, str) and not files.column_known(table, col):
                out.append(_problem(ERROR, f, f"tables.{table}.tests", f"{table} has no column {col!r}",
                                    "data tests may only name columns of their table"))

    for table, cols in files.created.items():
        if table not in sem_tables and table not in files.datasets():
            out.append(_problem(WARNING, f, f"tables.{table}", f"table {table} is created but not described",
                                "add it under tables: with a description"))
        for col in cols:
            if not text_of(files.column_entry(table, col)):
                out.append(_problem(WARNING, f, f"tables.{table}.columns.{col}", f"{table}.{col} is not described",
                                    "describe it under the table's columns: or the shared columns:"))
    return out


def manifest_problems(files: PluginFiles) -> list[dict[str, Any]]:
    f = "plugin.yaml"
    if f not in files.present:
        return [_problem(ERROR, f, "", "no plugin.yaml", "run this on a plugin's folder")]
    out: list[dict[str, str]] = []
    datasets = files.manifest.get("datasets")
    if datasets is not None and not isinstance(datasets, list):
        return [_problem(ERROR, f, "datasets", "datasets: must be a list", "one entry per table")]
    known = files.known_tables()
    for i, d in enumerate(datasets or []):
        name = d.get("name") if isinstance(d, dict) else None
        where = f"datasets[{name or i}]"
        for path, message in _schema.check(d, _schema.schema("dataset")):
            out.append(_problem(ERROR, f, f"{where}.{path}" if path != "(top level)" else where, message,
                                "see nousviz_sdk/schemas/dataset.schema.json"))
        if name and name not in (set(files.declared_tables()) | set(files.created) | set(files.sem_tables())) and known:
            out.append(_problem(WARNING, f, where, f"datasets: names {name}, which no database declares",
                                "add it under databases: or remove the entry"))
    tier = (files.manifest.get("evals") or {}).get("tier") if isinstance(files.manifest.get("evals"), dict) else None
    if tier is not None and tier not in ("A", "B", "C"):
        out.append(_problem(ERROR, f, "evals.tier", f"tier must be A, B or C; got {tier!r}", ""))
    return out + ai_problems(files)


def ai_problems(files: PluginFiles) -> list[dict[str, Any]]:
    """Problems in plugin.yaml's ``ai:`` block (what AI apps may read).

    NousViz hides the whole plugin from AI when the block's format is wrong,
    but a misspelled table or column hides nothing, so both are reported."""
    f, block = "plugin.yaml", files.manifest.get("ai")
    if block is None:
        return []
    see = "see nousviz_sdk/schemas/ai.schema.json; until it is fixed, NousViz hides the whole plugin from AI"
    out = [_problem(ERROR, f, "ai" if path == "(top level)" else f"ai.{path}", message, see)
           for path, message in _schema.check(block, _schema.schema("ai"))]
    if not isinstance(block, dict):
        return out
    # An empty value is not the same as leaving the key out; the schema check skips it.
    if "allowed" in block and block["allowed"] is None:
        out.append(_problem(ERROR, f, "ai.allowed", "must be boolean; got nothing", see))
    tables, columns = block.get("exclude_tables"), block.get("exclude_columns")
    tables = tables if isinstance(tables, list) else []
    columns = columns if isinstance(columns, dict) else {}
    if (tables or columns) and "allowed" not in block:
        out.append(_problem(WARNING, f, "ai.allowed", "not set, so AI can read nothing of this plugin",
                            "add allowed: true to let AI read what the lists don't hide"))
    out += [_problem(ERROR, f, f"ai.exclude_columns.{table}", "must be array; got nothing", see)
            for table, names in columns.items() if names is None]

    known = files.postgres_tables()
    for key, named in (("exclude_tables", tables), ("exclude_columns", columns)):
        for table in named:
            if isinstance(table, str) and table not in known:
                out.append(_problem(ERROR, f, f"ai.{key}", f"no Postgres table {table!r}, so this hides nothing",
                                    "name a table from databases: postgres: tables:"))
    for table, names in columns.items():
        if table not in files.created:      # not reported above as unknown: made outside the migrations
            continue
        for name in names if isinstance(names, list) else []:
            if isinstance(name, str) and name not in files.created[table]:
                out.append(_problem(WARNING, f, f"ai.exclude_columns.{table}",
                                    f"no migration creates {table}.{name}, so this hides nothing",
                                    "name each column exactly as the migration does; wildcards don't work here"))
    return out


def insight_problems(files: PluginFiles) -> list[dict[str, Any]]:
    f = "insights.yaml"
    if f not in files.present:
        return []
    out = _schema_problems(files.insights, "insights", f)
    for q in files.insights.get("queries") or []:
        if isinstance(q, dict) and q.get("sql") and not q.get("fallback_empty"):
            out.append(_problem(WARNING, f, f"queries[{q.get('id')}]", "no fallback_empty",
                                "set fallback_empty: true so an empty install shows nothing, not an error"))
    return out


def validate(plugin_root: str | Path | PluginFiles) -> list[dict[str, Any]]:
    """Every problem in the plugin's description files.

    Each is ``{level, file, path, message, fix}`` with level ``error`` (the
    file is wrong) or ``warning`` (something is undescribed or deprecated).
    A plugin with none of the optional files has warnings only. Reads files
    only; never raises on a missing or broken file."""
    files = plugin_root if isinstance(plugin_root, PluginFiles) else load(plugin_root)
    out = [_problem(ERROR, rel, "", f"does not parse: {msg}", "fix the YAML") for rel, msg in files.parse_errors.items()]
    out += manifest_problems(files)
    out += semantics_problems(files)
    out += metric_problems(files)
    out += question_problems(files)
    out += insight_problems(files)
    for rel, what in (("semantics.yaml", "table and column meanings"), ("evals/questions.yaml", "golden questions")):
        if rel not in files.present and "plugin.yaml" in files.present:
            out.append(_problem(WARNING, rel, "", f"no {rel}: the plugin has no {what}", f"add {rel}"))
    return out
