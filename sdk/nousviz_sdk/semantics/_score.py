"""score(), gaps(), inventory() and drift() (P233).

The score is D17's 100-point rubric (nousviz-plugin-authoring
``scripts/semantic-score.py``), moved here unchanged except for the golden
questions area:

  Tables   35  every declared table, on every engine, has a datasets:
               description (20); also a label and semantic_type (5);
               every ``fact`` table has agent notes, a second paragraph (10)
  Columns  20  every created column is described in semantics.yaml
  Metrics  15  every metric has a definition and a source (10); formulas (5)
  Context  15  entities, rules, glossary, sensitive, not_in_this_data (3 each)
  Testing  15  insights.yaml queries all fallback_empty (5); 8 valid golden
               questions (5); those questions carry key points (5)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._files import CONTEXT_SECTIONS, UNIT_TEXT, PluginFiles, load, resolve_data, text_of
from ._validate import ERROR, question_problems, validate

QUESTIONS_FOR_FULL_MARKS = 8
SCHEMA_VERSION = 1


def sdk_version() -> str:
    """The SDK version that computed a score (``scored_with``)."""
    try:
        from .. import __version__

        return str(__version__)
    except Exception:  # noqa: BLE001
        return "unknown"


def _as_files(plugin_root: str | Path | PluginFiles) -> PluginFiles:
    return plugin_root if isinstance(plugin_root, PluginFiles) else load(plugin_root)


def valid_questions(files: PluginFiles) -> list[dict[str, Any]]:
    """Questions with no error against them."""
    bad = {p.get("index") for p in question_problems(files) if p["level"] == ERROR}
    return [q for i, q in enumerate(files.questions()) if i not in bad and q.get("question") and q.get("verdict")]


def score(plugin_root: str | Path | PluginFiles) -> dict[str, Any]:
    """How well a plugin explains its data, out of 100, from its files alone."""
    files = _as_files(plugin_root)
    man, sem = files.manifest, files.semantics
    items: list[dict[str, Any]] = []

    def add(area: str, got: float, mx: int, why: str, todo: list[str] | None = None) -> None:
        items.append({"area": area, "got": round(got, 1), "max": mx, "why": why, "todo": todo or []})

    # ── Tables ──
    declared = files.declared_tables()
    ds = files.datasets()
    described = [t for t in declared if text_of((ds.get(t) or {}).get("description"))]
    labelled = [t for t in described if ds[t].get("label") and ds[t].get("semantic_type")]
    n = len(declared)
    add("Tables", 20 * len(described) / n if n else 0, 20,
        f"{len(described)}/{n} declared tables have a datasets: description",
        [f"datasets: entry for {t}" for t in declared if t not in described])
    add("Tables", 5 * len(labelled) / n if n else 0, 5,
        f"{len(labelled)}/{n} have a label and semantic_type",
        [f"label/semantic_type for {t}" for t in described if t not in labelled])
    facts = [t for t in described if ds[t].get("semantic_type") == "fact"]
    noted = [t for t in facts if "\n\n" in str(ds[t].get("description") or "").strip()]
    add("Tables", 10 * len(noted) / len(facts) if facts else 0, 10,
        f"{len(noted)}/{len(facts)} fact tables carry agent notes (how to read, sum, join)"
        if facts else "no table is marked semantic_type: fact",
        [f"agent notes for {t}" for t in facts if t not in noted]
        or ([] if facts else ["mark the tables holding the figures semantic_type: fact"]))

    # ── Columns ──
    allc = [(t, c) for t, cs in files.created.items() for c in cs]
    missing = [f"{t}.{c}" for t, c in allc if not text_of(files.column_entry(t, c))]
    add("Columns", 20 * (len(allc) - len(missing)) / len(allc) if allc else 0, 20,
        f"{len(allc) - len(missing)}/{len(allc)} created columns described in semantics.yaml"
        if allc else "no migrations found under storage/migrations/",
        [f"describe {x}" for x in missing])

    # ── Metrics ──
    mets = files.metrics()

    def defined(m: dict[str, Any]) -> bool:
        if m.get("_legacy"):
            return bool(text_of(m.get("definition") or m.get("description")) and m.get("source"))
        return bool(text_of(m.get("description")) and m.get("sql"))   # certified SQL is its own source

    good = [k for k, m in mets.items() if defined(m)]
    add("Metrics", 10 * len(good) / len(mets) if mets else 0, 10,
        f"{len(good)}/{len(mets)} metrics have a definition and a source" if mets
        else "no metrics in metrics.yaml or semantics.yaml",
        [f"definition and source for {k}" for k in mets if k not in good] or ([] if mets else ["add metrics.yaml"]))
    form = [k for k, m in mets.items() if m.get("formula") or m.get("sql")]
    add("Metrics", 5 if form else 0, 5, f"{len(form)} metrics give a formula",
        [] if form else ["give calculated metrics a formula (sql: in metrics.yaml)"])

    # ── Context ──
    have = [k for k in CONTEXT_SECTIONS if sem.get(k)]
    add("Context", 3 * len(have), 15, f"semantics.yaml has {len(have)}/{len(CONTEXT_SECTIONS)} context sections",
        [f"add {k}:" for k in CONTEXT_SECTIONS if k not in have])

    # ── Testing ──
    qs = [q for q in (files.insights.get("queries") or []) if isinstance(q, dict)]
    safe = [q for q in qs if q.get("sql") and q.get("fallback_empty")]
    add("Testing", 5 if qs and len(safe) == len(qs) else 0, 5,
        f"insights.yaml: {len(safe)}/{len(qs)} queries with fallback_empty" if qs else "no insights.yaml queries",
        [f"fallback_empty: true on {q.get('id')}" for q in qs if q not in safe] or ([] if qs else ["add insights.yaml"]))

    valid = valid_questions(files)
    invalid = len(files.questions()) - len(valid)
    reach = min(1.0, len(valid) / QUESTIONS_FOR_FULL_MARKS)
    add("Testing", 5 * reach, 5,
        f"{len(valid)} valid golden questions ({QUESTIONS_FOR_FULL_MARKS} for full marks)"
        + (f"; {invalid} with errors don't count" if invalid else ""),
        ([f"add {QUESTIONS_FOR_FULL_MARKS - len(valid)} more questions to evals/questions.yaml"]
         if len(valid) < QUESTIONS_FOR_FULL_MARKS else [])
        + (["fix the question errors that `check` lists"] if invalid else []))
    answerable = [q for q in valid if q.get("verdict") != "planned"]   # planned: no answer to describe yet
    with_points = [q for q in answerable if q.get("key_points")]
    share = len(with_points) / len(answerable) if answerable else 0
    add("Testing", 5 * share * reach, 5,
        f"{len(with_points)}/{len(answerable)} questions (not counting planned) say what a good answer covers",
        [f"key_points for {q.get('id')}" for q in answerable if q not in with_points])

    areas: dict[str, list[float]] = {}
    for i in items:
        a = areas.setdefault(i["area"], [0, 0])
        a[0] += i["got"]
        a[1] += i["max"]
    return {"plugin": files.name, "version": str(man.get("version") or ""),
            "total": round(sum(i["got"] for i in items)),
            "areas": {k: [round(v[0], 1), int(v[1])] for k, v in areas.items()},
            "items": items, "scored_with": sdk_version()}


def gaps(plugin_root: str | Path | PluginFiles) -> list[dict[str, Any]]:
    """What to add, as data: the score's "→" lines, largest gain first."""
    out: list[dict[str, Any]] = []
    for item in score(plugin_root)["items"]:
        lost = round(item["max"] - item["got"], 1)
        each = round(lost / len(item["todo"]), 2) if item["todo"] else 0
        out += [{"area": item["area"], "todo": todo, "points": each} for todo in item["todo"]]
    return sorted(out, key=lambda g: -g["points"])


def freshness_note(freshness: Any) -> str:
    """A dataset's freshness in words, for people and agents."""
    if not isinstance(freshness, dict):
        return ""
    parts = []
    if freshness.get("updates"):
        parts.append(f"updates {str(freshness['updates']).replace('_', ' ')}")
    if freshness.get("lag"):
        parts.append(f"data may arrive up to {freshness['lag']} late")
    latest = freshness.get("partial_latest")
    if latest in ("day", "month"):
        parts.append(f"this {latest} is partial")
    return "; ".join(parts)


def inventory(plugin_root: str | Path | PluginFiles) -> dict[str, Any]:
    """Everything a plugin says about its data, as one object: datasets with
    their columns, metrics, golden questions with verdicts, score, gaps and
    problems. Feeds the plugin builder, the data guide, agents and MCP.
    Validates against ``schemas/inventory.schema.json``. Reads files only."""
    files = _as_files(plugin_root)
    man, sem = files.manifest, files.semantics
    ds, sem_tables = files.datasets(), files.sem_tables()
    sensitive = files.sensitive_columns()

    names = list(dict.fromkeys(files.declared_tables() + list(ds) + list(sem_tables)))
    datasets = []
    for name in names:
        d, t = ds.get(name) or {}, sem_tables.get(name) or {}
        own = t.get("columns") or {}
        cols = []
        for col in list(dict.fromkeys(files.created.get(name, []) + list(own))):
            entry = files.column_entry(name, col)
            c: dict[str, Any] = {"name": col, "description": text_of(entry)}
            if entry.get("unit"):
                c["unit"] = str(entry["unit"])
            if entry.get("dimension"):
                c["dimension"] = str(entry["dimension"])
            if entry.get("sensitive") or col in sensitive or f"{name}.{col}" in sensitive:
                c["sensitive"] = True
            cols.append(c)
        fresh = next((x.get("freshness") for x in (d, t) if isinstance(x.get("freshness"), dict)), None)
        datasets.append({
            "name": name,
            "label": str(d.get("label") or t.get("label") or name),
            "db": str(d.get("db") or t.get("db") or ""),
            "semantic_type": str(d.get("semantic_type") or t.get("semantic_type") or ""),
            "grain": text_of(d.get("grain") or t.get("grain")),
            "description": str(d.get("description") or t.get("description") or "").strip(),
            "freshness": fresh,
            "freshness_note": freshness_note(fresh),
            "tests": t.get("tests") if isinstance(t.get("tests"), dict) else {},
            "columns": cols,
        })

    metrics = []
    for mid, m in files.metrics().items():
        metrics.append({
            "id": mid,
            "label": str(m.get("label") or mid),
            "description": text_of(m.get("description") or m.get("definition")),
            "sql": str(m.get("sql") or ""),
            "formula": str(m.get("formula") or ""),
            "table": str(m.get("table") or ""),
            "unit": str(m.get("unit") or ""),
            "caveat": str(m.get("caveat") or ""),
            "certified": bool(m.get("certified")) and not m.get("_legacy"),
            "same_as": str(m.get("same_as") or ""),
            "differs": text_of(m.get("differs")),
            "source": "semantics.yaml" if m.get("_legacy") else "metrics.yaml",
        })

    valid_ids = {id(q) for q in valid_questions(files)}
    questions, coverage = [], {}
    for q in files.questions():
        verdict = str(q.get("verdict") or "")
        coverage[verdict] = coverage.get(verdict, 0) + 1
        named = q.get("metric")
        questions.append({
            "id": str(q.get("id") or ""),
            "question": text_of(q.get("question")),
            "audience": [q["audience"]] if isinstance(q.get("audience"), str) and q["audience"]
            else [str(x) for x in q.get("audience") or []],
            "verdict": verdict,
            "data": [f"{t}.{c}" if t and c else (t or e) for e, t, c in resolve_data(files, q.get("data") or [])],
            "missing": text_of(q.get("missing")),
            "key_points": [str(k) for k in q.get("key_points") or []],
            "metric": [named] if isinstance(named, str) else [str(x) for x in named or []],
            "tool": str(q.get("tool") or ""),
            "expected_shape": str(q.get("expected_shape") or ""),
            "learning_only": bool(q.get("learning_only")),
            "valid": id(q) in valid_ids,
        })

    sc = score(files)
    return {
        "schema_version": SCHEMA_VERSION,
        "scored_with": sc["scored_with"],
        "plugin": {"name": files.name, "version": str(man.get("version") or ""),
                   "display_name": str(man.get("display_name") or sem.get("display_name") or files.name)},
        "tier": files.tier(),
        "answer_standard": [str(x) for x in (files.evals.get("answer_standard") or [])],
        "datasets": datasets,
        "metrics": metrics,
        "questions": questions,
        "coverage": coverage,
        "context": {
            "purpose": text_of(sem.get("purpose")),
            "rules": sem.get("rules") or {},
            "glossary": sem.get("glossary") or {},
            "not_in_this_data": sem.get("not_in_this_data") or [],
            "units": {k: v for k, v in UNIT_TEXT.items() if v},
        },
        "score": sc,
        "gaps": gaps(files),
        "problems": validate(files),
    }


def drift(plugin_root: str | Path | PluginFiles, live_columns: dict[str, list[str]]) -> dict[str, list[str]]:
    """Compare the files with the columns a live database has.

    ``live_columns`` is {table: [columns]}, supplied by the caller (core or
    a plugin); the SDK itself opens no connection. Returns:
      undescribed            table.column in the database, with no description
      missing_in_database    table.column described or created, not in the database
      undeclared_tables      tables in the database that the plugin doesn't declare
      missing_tables         declared tables the database doesn't have
    """
    files = _as_files(plugin_root)
    known = files.known_tables()
    live = {t: list(cols or []) for t, cols in (live_columns or {}).items()}
    out: dict[str, list[str]] = {"undescribed": [], "missing_in_database": [],
                                 "undeclared_tables": sorted(t for t in live if t not in known),
                                 "missing_tables": sorted(t for t in files.declared_tables() if t not in live)}
    for table, cols in live.items():
        if table not in known:
            continue
        for col in cols:
            if not text_of(files.column_entry(table, col)):
                out["undescribed"].append(f"{table}.{col}")
        expected = list(dict.fromkeys(files.created.get(table, [])
                                      + list((files.sem_tables().get(table) or {}).get("columns") or {})))
        out["missing_in_database"] += [f"{table}.{c}" for c in expected if c not in cols]
    return out
