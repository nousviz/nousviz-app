"""Reading a plugin's data-description files (P233).

Everything here reads files only: no database, no network. A file that is
missing is an empty document; a file that does not parse is remembered in
``PluginFiles.parse_errors`` so ``validate()`` can report it with the rest.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Units a column or metric may carry, and how each reads at the end of a
# database comment ('' = not shown). Other units are allowed, with a warning.
UNIT_TEXT = {
    "money_native": "money in the row's currency",
    "usd": "US dollars",
    "count": "count",
    "pct": "percent",
    "percent": "percent",
    "ratio": "ratio",
    "date": "date",
    "timestamp_utc": "UTC time",
    "duration_s": "seconds",
    "flag": "flag",
    "id": "id",
    "text": "",
}

# Join keys plugins agree on (P233 additions, 3). A plugin's own dimensions
# are written "<plugin-name>:<dimension>".
SHARED_DIMENSIONS = ("date", "country_iso2", "currency_iso4217", "domain", "url", "program_id", "brand")

CONTEXT_SECTIONS = ("entities", "rules", "glossary", "sensitive", "not_in_this_data")
VERDICTS = ("answerable", "partly", "other_data", "planned")

_NOT_A_COLUMN = {"PRIMARY", "INDEX", "CONSTRAINT", "UNIQUE", "PROJECTION", "FOREIGN", "CHECK", "KEY", "EXCLUDE"}
_CREATE = re.compile(
    r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+[`\"]?([\w.]+)[`\"]?\s*\((.*?)\)\s*(?:ENGINE|;|$)", re.S | re.I)
_ADD = re.compile(
    r"ALTER\s+TABLE\s+[`\"]?([\w.]+)[`\"]?\s+ADD\s+COLUMN(?:\s+IF\s+NOT\s+EXISTS)?\s+[`\"]?(\w+)", re.I)


def _is_constraint(word: str) -> bool:
    """Whether a line's first word starts a constraint or index, not a
    column. ``key`` and ``index`` are also ordinary column names: they count
    as a constraint only when written in capitals or quoted as a keyword."""
    bare = word.strip('`"')
    if bare.upper() in ("KEY", "INDEX"):
        return bare.isupper() and bare == word
    return bare.upper() in _NOT_A_COLUMN


def _top_level_parts(body: str) -> list[str]:
    """A CREATE TABLE body split on the commas outside parentheses and
    quotes, so one definition per part whether the statement is written on
    one line or many."""
    parts, depth, quote, start = [], 0, "", 0
    for i, ch in enumerate(body):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"`":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(body[start:i])
            start = i + 1
    parts.append(body[start:])
    return [p.strip() for p in parts if p.strip()]


def created_columns(root: Path) -> dict[str, list[str]]:
    """{table: [columns in creation order]} from CREATE TABLE and ALTER TABLE
    … ADD COLUMN in the up migrations: any engine, any depth under
    storage/migrations/, the plugin's own first and then each module's
    (modules/<name>/storage/migrations/)."""
    out: dict[str, list[str]] = {}
    root = Path(root)
    folders = [root / "storage" / "migrations"] + sorted((root / "modules").glob("*/storage/migrations"))
    for f in [f for mig in folders if mig.exists() for f in sorted(mig.rglob("*.sql"))]:
        if f.name.endswith("_down.sql"):
            continue
        sql = re.sub(r"--[^\n]*", "", f.read_text(errors="replace"))
        for m in _CREATE.finditer(sql):
            cols = out.setdefault(m.group(1).split(".")[-1], [])
            for piece in _top_level_parts(m.group(2)):
                words = piece.split()
                if words and re.match(r"^[`\"]?\w+[`\"]?$", words[0]) and not _is_constraint(words[0]):
                    name = words[0].strip('`"')
                    if name not in cols:
                        cols.append(name)
        for m in _ADD.finditer(sql):
            cols = out.setdefault(m.group(1).split(".")[-1], [])
            if m.group(2) not in cols:
                cols.append(m.group(2))
    return out


def text_of(value: Any) -> str:
    """A description as one line, from a string or a {description|definition} entry."""
    if isinstance(value, dict):
        value = value.get("description") or value.get("definition") or ""
    return " ".join(str(value or "").split())


@dataclass
class PluginFiles:
    """A plugin's description files, parsed once."""

    root: Path
    manifest: dict[str, Any] = field(default_factory=dict)
    semantics: dict[str, Any] = field(default_factory=dict)
    metrics_file: dict[str, Any] = field(default_factory=dict)
    insights: dict[str, Any] = field(default_factory=dict)
    evals: dict[str, Any] = field(default_factory=dict)
    modules: dict[str, dict[str, Any]] = field(default_factory=dict)   # modules/<name>/module.yaml
    created: dict[str, list[str]] = field(default_factory=dict)
    present: set[str] = field(default_factory=set)
    parse_errors: dict[str, str] = field(default_factory=dict)

    # ── tables ──
    @property
    def name(self) -> str:
        return str(self.manifest.get("name") or self.root.name)

    def declared_tables(self) -> list[str]:
        """Tables under ``databases:`` in plugin.yaml and in each module's
        module.yaml, on every engine."""
        out: list[str] = []
        for doc in [self.manifest, *self.modules.values()]:
            dbs = doc.get("databases") if isinstance(doc, dict) else None
            for spec in (dbs or {}).values() if isinstance(dbs, dict) else []:
                for t in (spec or {}).get("tables") or [] if isinstance(spec, dict) else []:
                    name = t if isinstance(t, str) else (t or {}).get("name")
                    if name and name not in out:
                        out.append(name)
        return out

    def postgres_tables(self) -> set[str]:
        """Tables under ``databases: postgres:`` in plugin.yaml and in each
        module's module.yaml."""
        out: set[str] = set()
        for doc in [self.manifest, *self.modules.values()]:
            dbs = doc.get("databases")
            spec = dbs.get("postgres") if isinstance(dbs, dict) else None
            tables = spec.get("tables") if isinstance(spec, dict) else None
            out |= {t for t in tables or [] if isinstance(t, str)}
        return out

    def datasets(self) -> dict[str, dict[str, Any]]:
        return {d.get("name"): d for d in self.manifest.get("datasets") or [] if isinstance(d, dict) and d.get("name")}

    def sem_tables(self) -> dict[str, dict[str, Any]]:
        return {k: (v or {}) for k, v in (self.semantics.get("tables") or {}).items() if isinstance(v or {}, dict)}

    def known_tables(self) -> set[str]:
        return set(self.declared_tables()) | set(self.datasets()) | set(self.sem_tables()) | set(self.created)

    # ── columns ──
    def column_entry(self, table: str, column: str) -> dict[str, Any]:
        """A column's entry as a dict: the table's own, else the shared one.
        A plain-string description becomes {"description": …}."""
        own = (self.sem_tables().get(table) or {}).get("columns") or {}
        entry = own.get(column)
        if entry is None:
            entry = (self.semantics.get("columns") or {}).get(column)
        if isinstance(entry, str):
            return {"description": entry}
        return entry if isinstance(entry, dict) else {}

    def column_known(self, table: str, column: str) -> bool:
        """Whether ``table.column`` exists as far as the files can tell: a
        created column, or (for a view, which no migration creates as a
        table) one the table or the shared ``columns:`` section describes."""
        own = (self.sem_tables().get(table) or {}).get("columns") or {}
        names = list(self.created.get(table, [])) + list(own)
        if table not in self.created:
            names += list(self.semantics.get("columns") or {})
        if column.endswith("*"):   # prefix_* : at least one column with that prefix
            return any(n.startswith(column[:-1]) for n in names)
        return column in names

    def sensitive_columns(self) -> set[str]:
        """Column names (bare or table.column) marked sensitive anywhere."""
        out: set[str] = set()
        sens = self.semantics.get("sensitive")
        if isinstance(sens, dict):
            for v in sens.values():
                if isinstance(v, list):
                    out |= {str(x) for x in v}
        elif isinstance(sens, list):
            out |= {str(x) for x in sens}
        for col, entry in (self.semantics.get("columns") or {}).items():
            if isinstance(entry, dict) and entry.get("sensitive"):
                out.add(col)
        for table, t in self.sem_tables().items():
            for col, entry in (t.get("columns") or {}).items():
                if isinstance(entry, dict) and entry.get("sensitive"):
                    out.add(f"{table}.{col}")
        return out

    # ── metrics ──
    def metrics(self) -> dict[str, dict[str, Any]]:
        """Every metric by id. ``metrics.yaml`` is the home (P233 A2); metrics
        still under ``semantics.yaml`` → ``metrics:`` are read too, marked
        ``_legacy``. On a clash metrics.yaml wins."""
        out: dict[str, dict[str, Any]] = {}
        for key, m in (self.semantics.get("metrics") or {}).items():
            if isinstance(m, dict):
                out[str(key)] = {**m, "id": str(key), "_legacy": True}
        for m in self.metrics_file.get("metrics") or []:
            if isinstance(m, dict) and m.get("id"):
                out[str(m["id"])] = dict(m)
        return out

    # ── questions ──
    def questions(self) -> list[dict[str, Any]]:
        ev = self.evals.get("questions") if isinstance(self.evals, dict) else self.evals
        return [q for q in (ev or []) if isinstance(q, dict)]

    def tier(self) -> str | None:
        for src in (self.manifest.get("evals"), self.evals.get("evals") if isinstance(self.evals, dict) else None):
            if isinstance(src, dict) and src.get("tier"):
                return str(src["tier"])
        return None


FILES = {
    "manifest": "plugin.yaml",
    "semantics": "semantics.yaml",
    "metrics_file": "metrics.yaml",
    "insights": "insights.yaml",
    "evals": "evals/questions.yaml",
}


def source_files(plugin_root: str | Path) -> list[Path]:
    """Every file ``load`` reads for a plugin, whether or not it exists yet:
    the five description files, each module's manifest and the up
    migrations. A caller that caches ``inventory()`` (core's semantic index)
    watches these and rebuilds when one changes, appears or goes away."""
    root = Path(plugin_root).resolve()
    out = [root / rel for rel in FILES.values()]
    out += sorted((root / "modules").glob("*/module.yaml"))
    folders = [root / "storage" / "migrations"] + sorted((root / "modules").glob("*/storage/migrations"))
    for mig in folders:
        if mig.exists():
            out.append(mig)
            out += [f for f in sorted(mig.rglob("*.sql")) if not f.name.endswith("_down.sql")]
    return out


def load(plugin_root: str | Path) -> PluginFiles:
    """Parse a plugin's description files. Never raises on a missing or
    broken file: see ``PluginFiles.present`` and ``parse_errors``."""
    root = Path(plugin_root).resolve()
    files = PluginFiles(root=root)
    for attr, rel in FILES.items():
        path = root / rel
        if not path.exists():
            continue
        files.present.add(rel)
        try:
            data = yaml.safe_load(path.read_text())
        except yaml.YAMLError as e:
            files.parse_errors[rel] = " ".join(str(e).split())[:300]
            continue
        if attr == "evals" and isinstance(data, list):   # a bare list of questions
            data = {"version": 1, "questions": data}
        if data is not None and not isinstance(data, dict):
            files.parse_errors[rel] = f"top level must be a mapping, got {type(data).__name__}"
            continue
        setattr(files, attr, data or {})
    for path in sorted((root / "modules").glob("*/module.yaml")):
        try:
            doc = yaml.safe_load(path.read_text())
        except yaml.YAMLError as e:
            files.parse_errors[path.relative_to(root).as_posix()] = " ".join(str(e).split())[:300]
            continue
        if isinstance(doc, dict):
            files.modules[path.parent.name] = doc
    files.created = created_columns(root)
    return files


def resolve_data(files: PluginFiles, entries: list[Any]) -> list[tuple[str, str | None, str | None]]:
    """A question's ``data`` list as (entry, table, column) triples.

    ``table.column`` names both. A bare name is a table when one is known by
    that name; otherwise it is a column of the entry before it
    (``[t.a, b, c]`` reads t.a, t.b, t.c). Table is None when it can't be
    placed."""
    tables = files.known_tables()
    out: list[tuple[str, str | None, str | None]] = []
    last: str | None = None
    for raw in entries or []:
        entry = str(raw)
        if "." in entry:
            table, column = entry.split(".", 1)
            last = table
            out.append((entry, table, column))
        elif entry in tables:
            last = entry
            out.append((entry, entry, None))
        else:
            out.append((entry, last, entry if last else None))
    return out
