"""
The default connection a database utility (MySQL, ClickHouse) provides.

A utility such as ``mysql`` declares ``provides: [mysql]`` and a connection
form (host, port, user, password, database). NousViz keeps one default named
connection per engine ("MySQL (Default)") that dashboards, the query API and
AI apps use. This module keeps that connection in step with the form:

* ``create_on_install``: on install, create the default only when the form's
  own defaults fill every required field. The MySQL utility has no default
  user or password, so nothing is created until an admin fills the form,
  instead of a connection to localhost:3306 that can never sign in.
* ``form_values``: what the form shows, read from the default connection
  when there is one, so the form edits the connection actually in use.
* ``plan_from_form`` / ``apply_plan``: create or update the default from
  the saved form; the route tests the planned config before applying it,
  so a typo never breaks the connection dashboards use.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from .connection_secrets import MASK, seal_config

logger = logging.getLogger(__name__)

ENGINES = ("mysql", "clickhouse", "postgres")
_CONFIG_KEYS = ("host", "port", "user", "password", "database")


def engines_of(meta: dict) -> list[str]:
    """The engines a utility manifest provides a default connection for."""
    if meta.get("type") != "utility":
        return []
    return [p for p in (meta.get("provides") or []) if p in ENGINES]


def _fields(meta: dict) -> list[dict]:
    conns = meta.get("connections") or []
    return list((conns[0] if conns else {}).get("fields") or [])


def _has(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def missing_required(meta: dict, values: dict) -> list[str]:
    """Required form fields that have no value."""
    return [f["name"] for f in _fields(meta)
            if f.get("required") and not _has(values.get(f["name"]))]


def _config(meta: dict, values: dict) -> dict:
    """The connection config from form values (strings, as the drivers expect)."""
    names = {f["name"] for f in _fields(meta)}
    return {k: str(values[k]) for k in _CONFIG_KEYS
            if k in names and _has(values.get(k))}


def _name(meta: dict, engine: str) -> str:
    return f"{meta.get('display_name') or engine.title()} (Default)"


def _default_row(cur, engine: str):
    cur.execute("SELECT id, config FROM connections WHERE type = %s AND is_default = true "
                "ORDER BY created_at LIMIT 1", (engine,))
    row = cur.fetchone()
    if not row:
        return None
    conn_id, cfg = row[0], row[1]
    return conn_id, (cfg if isinstance(cfg, dict) else json.loads(cfg or "{}"))


def create_on_install(cur, meta: dict) -> list[str]:
    """Create each provided engine's default connection when none exists and
    the manifest defaults fill every required field. Returns the engines a
    connection was created for."""
    created = []
    defaults = {f["name"]: f["default"] for f in _fields(meta) if _has(f.get("default"))}
    for engine in engines_of(meta):
        if _default_row(cur, engine):
            continue
        missing = missing_required(meta, defaults)
        if missing:
            logger.info("Not creating a default %s connection until %s is set",
                        engine, ", ".join(missing))
            continue
        cur.execute("INSERT INTO connections (name, type, config, is_default) VALUES (%s, %s, %s, true)",
                    (_name(meta, engine), engine, json.dumps(seal_config(_config(meta, defaults)))))
        created.append(engine)
    return created


def form_values(cur, meta: dict) -> dict | None:
    """The form's values from the default connection, password masked; None
    when the utility provides no engine or no default connection exists."""
    for engine in engines_of(meta):
        found = _default_row(cur, engine)
        if not found:
            continue
        cfg = found[1]
        out = {}
        for f in _fields(meta):
            name = f["name"]
            if name == "password":
                out[name] = MASK if cfg.get("password") else ""
            else:
                out[name] = str(cfg[name]) if _has(cfg.get(name)) else ""
        return out
    return None


def plan_from_form(cur, meta: dict, values: dict, stored_secret=None) -> dict | None:
    """What saving the form would write to the default connection.

    ``values`` holds what was posted. A masked or empty password keeps the
    one already in use: the default connection's, else ``stored_secret()``
    (the utility's saved credential). Returns None when the utility
    provides no engine, else ``{"type", "id", "config", "missing"}``:
    ``id`` is the default connection to update (None: create one),
    ``config`` has the password sealed, ``missing`` lists required fields
    still empty. Writes nothing, so the caller can test ``config`` first.
    """
    engines = engines_of(meta)
    if not engines:
        return None
    engine = engines[0]
    found = _default_row(cur, engine)
    merged = dict(values)
    if not _has(merged.get("password")) or merged.get("password") == MASK:
        merged.pop("password", None)
        old = found[1].get("password") if found else None
        if not _has(old) and stored_secret:
            old = stored_secret()
        if _has(old):
            merged["password"] = old
    return {"type": engine, "id": str(found[0]) if found else None,
            "config": seal_config(_config(meta, merged)),
            "missing": missing_required(meta, merged)}


def apply_plan(cur, meta: dict, plan: dict, actor_id=None) -> str:
    """Write a plan from ``plan_from_form``; returns the connection id."""
    cfg = json.dumps(plan["config"])
    if plan["id"]:
        cur.execute("UPDATE connections SET config = %s, updated_at = now() WHERE id = %s",
                    (cfg, plan["id"]))
        return plan["id"]
    cur.execute("INSERT INTO connections (name, type, config, is_default, created_by) "
                "VALUES (%s, %s, %s, true, %s) RETURNING id",
                (_name(meta, plan["type"]), plan["type"], cfg, actor_id))
    return str(cur.fetchone()[0])
