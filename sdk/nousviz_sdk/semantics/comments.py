"""Descriptions written where SQL tools read them, and the generated
``datasets:`` block (P233, from P221's design and the StatsDrone plugins).

Agents and SQL tools see a table's names and its database comments, not
repo files. These helpers turn semantics.yaml into:

* Postgres ``COMMENT`` statements, shipped as a migration (a plugin's role
  does not own its tables, so it cannot comment them at run time);
* ClickHouse ``ALTER … COMMENT`` statements, applied by the plugin when it
  ensures its schema, changing only what differs;
* the ``datasets:`` section of plugin.yaml, for cores that read table
  meaning from the manifest.

The pure functions take the parsed files, so they test without a database.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Iterable

from ._files import UNIT_TEXT, PluginFiles, load, text_of

DATASETS_START = "# ── Datasets (generated from semantics.yaml — do not edit) ──"
DATASETS_END = "# ── End of generated datasets ──"
CATALOG_DBS = ("postgres", "clickhouse", "mysql")


def _files(plugin: str | Path | PluginFiles) -> PluginFiles:
    return plugin if isinstance(plugin, PluginFiles) else load(plugin)


def _paragraphs(text: Any) -> str:
    paras = [" ".join(p.split()) for p in str(text or "").split("\n\n")]
    return "\n\n".join(p for p in paras if p)


def tables(plugin: str | Path | PluginFiles, db: str) -> list[str]:
    """Described tables of one database (``postgres``, ``clickhouse``, …)."""
    return [name for name, t in _files(plugin).sem_tables().items() if t.get("db") == db]


def table_comment(plugin: str | Path | PluginFiles, table: str) -> str:
    return text_of((_files(plugin).sem_tables().get(table) or {}).get("description"))


def column_comment(plugin: str | Path | PluginFiles, table: str, column: str) -> str:
    """A column's description, plus its unit when it has one."""
    entry = _files(plugin).column_entry(table, column)
    text = text_of(entry)
    unit = UNIT_TEXT.get(str(entry.get("unit") or ""), "")
    if text and unit:
        text = f"{text} Unit: {unit}." if text.endswith(".") else f"{text}. Unit: {unit}."
    return text


# ── Postgres ──

def _pg_str(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def postgres_comments_sql(plugin: str | Path | PluginFiles) -> str:
    """COMMENT statements for every described Postgres table and its columns,
    in migration order, so the output is stable."""
    files = _files(plugin)
    lines = ["-- Generated from semantics.yaml by `python -m nousviz_sdk.semantics build-comments`.",
             "-- Do not edit by hand: change semantics.yaml and rebuild.", ""]
    for table in tables(files, "postgres"):
        lines.append(f"COMMENT ON TABLE {table} IS {_pg_str(table_comment(files, table))};")
        for col in files.created.get(table, []):
            text = column_comment(files, table, col)
            if text:
                lines.append(f"COMMENT ON COLUMN {table}.{col} IS {_pg_str(text)};")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def postgres_comments_down_sql(plugin: str | Path | PluginFiles) -> str:
    files = _files(plugin)
    lines = ["-- Clears the comments set by the matching up migration.", ""]
    for table in tables(files, "postgres"):
        lines.append(f"COMMENT ON TABLE {table} IS NULL;")
        lines += [f"COMMENT ON COLUMN {table}.{col} IS NULL;" for col in files.created.get(table, [])]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ── ClickHouse ──

def _ch_str(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def clickhouse_statements(plugin: str | Path | PluginFiles, current_tables: Iterable[dict[str, Any]],
                          current_columns: Iterable[dict[str, Any]]) -> list[str]:
    """ALTERs that bring ClickHouse comments in line with semantics.yaml.

    ``current_tables``: rows {name, comment} from system.tables;
    ``current_columns``: rows {table, name, comment} from system.columns.
    Only tables that exist and are described are touched, and only where
    the comment differs, so a second run returns nothing."""
    files = _files(plugin)
    described = set(tables(files, "clickhouse"))
    out: list[str] = []
    for row in current_tables:
        name = row.get("name")
        if name in described:
            want = table_comment(files, name)
            if want and want != (row.get("comment") or ""):
                out.append(f"ALTER TABLE `{name}` MODIFY COMMENT {_ch_str(want)}")
    by_table: dict[str, list[str]] = {}
    for row in current_columns:
        table, col = row.get("table"), row.get("name")
        if table not in described:
            continue
        want = column_comment(files, table, col)
        if want and want != (row.get("comment") or ""):
            by_table.setdefault(table, []).append(f"COMMENT COLUMN `{col}` {_ch_str(want)}")
    for table in sorted(by_table):
        out.append(f"ALTER TABLE `{table}` " + ", ".join(by_table[table]))
    return out


def apply_clickhouse_comments(plugin: str | Path | PluginFiles,
                              query: Callable[[str], Iterable[dict[str, Any]]],
                              execute: Callable[[str], Any],
                              database: str, table_prefix: str = "") -> dict[str, Any]:
    """Set ClickHouse table and column comments from semantics.yaml.

    The plugin supplies ``query(sql) -> rows`` and ``execute(sql)`` for its
    own ClickHouse connection; the SDK opens none. Never raises: a comment
    is a nicety, never a reason for a sync to fail."""
    try:
        if not all(c.isalnum() or c == "_" for c in database + table_prefix):
            raise ValueError("database and table_prefix must be plain identifiers")
        like = f" AND startsWith(name, '{table_prefix}')" if table_prefix else ""
        like_t = f" AND startsWith(table, '{table_prefix}')" if table_prefix else ""
        current_tables = list(query(f"SELECT name, comment FROM system.tables WHERE database = '{database}'{like}"))
        current_columns = list(query(
            f"SELECT table, name, comment FROM system.columns WHERE database = '{database}'{like_t}"))
        statements = clickhouse_statements(plugin, current_tables, current_columns)
        for stmt in statements:
            execute(stmt)
        return {"statements": len(statements)}
    except Exception as e:  # noqa: BLE001 — comments must never fail a sync
        return {"statements": 0, "error": str(e)[:300]}


# ── plugin.yaml datasets: ──

def datasets_block(plugin: str | Path | PluginFiles) -> list[dict[str, Any]]:
    """The ``datasets:`` entries semantics.yaml implies: one per described
    table, its description followed by its agent notes."""
    out = []
    for name, t in _files(plugin).sem_tables().items():
        if t.get("db") not in CATALOG_DBS:
            continue
        description = text_of(t.get("description"))
        notes = _paragraphs(t.get("agent_notes"))
        entry: dict[str, Any] = {
            "name": name,
            "label": text_of(t.get("label")) or name,
            "description": f"{description}\n\n{notes}" if notes else description,
            "grain": text_of(t.get("grain")),
            "semantic_type": text_of(t.get("semantic_type")),
            "db": text_of(t.get("db")),
        }
        if isinstance(t.get("freshness"), dict):
            entry["freshness"] = t["freshness"]
        out.append(entry)
    return out


def datasets_yaml(plugin: str | Path | PluginFiles) -> str:
    """The generated section of plugin.yaml, markers included."""
    import yaml

    class _Dumper(yaml.SafeDumper):
        pass

    def _str(dumper: Any, value: str) -> Any:
        return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|" if "\n" in value else None)

    _Dumper.add_representer(str, _str)
    body = yaml.dump({"datasets": datasets_block(plugin)}, Dumper=_Dumper, sort_keys=False, allow_unicode=True,
                     width=100)
    return f"{DATASETS_START}\n{body}{DATASETS_END}\n"


def replace_datasets_section(manifest_text: str, section: str) -> str:
    """plugin.yaml with its generated datasets section replaced (or appended)."""
    if DATASETS_START in manifest_text and DATASETS_END in manifest_text:
        head, rest = manifest_text.split(DATASETS_START, 1)
        _, tail = rest.split(DATASETS_END, 1)
        return head + section.rstrip("\n") + tail
    return manifest_text.rstrip("\n") + "\n\n\n" + section
