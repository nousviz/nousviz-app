"""
The default connection a database utility (MySQL, ClickHouse) provides.

A utility such as ``mysql`` declares ``provides: [mysql]`` and a connection
form (host, port, user, password, database). NousViz keeps one default named
connection per engine ("MySQL (Default)") that dashboards, the query API and
AI apps use. This module keeps that connection in step with the form:

* ``create_on_install``: on install, create the default only when every
  required field has a value: from the form's defaults, or from what the
  install hook set up (the bundled ClickHouse's generated password). The
  MySQL utility has no default user or password, so nothing is created
  until an admin fills the form.
* ``pick_install_mode``: a utility may offer install choices, such as
  ClickHouse on this server or an existing ClickHouse.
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


def install_modes(meta: dict) -> list[dict]:
    """The install choices a utility declares (``install_modes:``), e.g.
    ClickHouse's "on this server" vs "an existing server". Empty: one way."""
    modes = meta.get("install_modes") or []
    return [m for m in modes if isinstance(m, dict) and m.get("value")]


def pick_install_mode(meta: dict, requested: str | None) -> dict | None:
    """The mode to install with: the one requested, else the first declared.
    None when the utility declares no modes. Raises ValueError for an
    unknown mode."""
    modes = install_modes(meta)
    if not modes:
        if requested:
            raise ValueError("This plugin has no install options.")
        return None
    if not requested:
        return modes[0]
    for m in modes:
        if m["value"] == requested:
            return m
    raise ValueError(f"Unknown install option {requested!r}. Use one of: "
                     + ", ".join(m["value"] for m in modes) + ".")


def hook_values(meta: dict, env_file) -> dict:
    """Connection values an install hook wrote to .env as PREFIX_FIELD=value
    (the bundled ClickHouse writes CLICKHOUSE_PASSWORD and the rest). The
    running API doesn't re-read .env, so the hook's values are read here."""
    from pathlib import Path
    conns = meta.get("connections") or []
    prefix = str((conns[0] if conns else {}).get("env_prefix") or "").upper()
    path = Path(env_file)
    if not prefix or not path.exists():
        return {}
    from dotenv import dotenv_values
    env = dotenv_values(path)
    out = {}
    for f in _fields(meta):
        val = env.get(prefix + f["name"].upper())
        if _has(val):
            out[f["name"]] = val
    return out


def _same_server(cfg: dict, values: dict) -> bool:
    local = {"localhost", "127.0.0.1", "::1"}
    host_a, host_b = str(cfg.get("host", "")), str(values.get("host", ""))
    same_host = host_a == host_b or (host_a in local and host_b in local)
    return same_host and str(cfg.get("port", "")) == str(values.get("port", ""))


def create_on_install(cur, meta: dict, values: dict | None = None) -> list[tuple[str, str]]:
    """Set up each provided engine's default connection at install.

    ``values`` are what the install hook set up (see ``hook_values``), laid
    over the manifest defaults. A connection is created only when every
    required field has a value. An existing default for the same server
    that has no password (made by an older install) gets the hook's
    password. Returns ``[(engine, "created" | "repaired")]``.
    """
    done = []
    defaults = {f["name"]: f["default"] for f in _fields(meta) if _has(f.get("default"))}
    merged = {**defaults, **(values or {})}
    for engine in engines_of(meta):
        found = _default_row(cur, engine)
        if found:
            conn_id, cfg = found
            if (values and _has(merged.get("password")) and not _has(cfg.get("password"))
                    and _same_server(cfg, merged)):
                cur.execute("UPDATE connections SET config = %s, updated_at = now() WHERE id = %s",
                            (json.dumps(seal_config({**cfg, **_config(meta, merged)})), conn_id))
                done.append((engine, "repaired"))
            continue
        missing = missing_required(meta, merged)
        if missing:
            logger.info("Not creating a default %s connection until %s is set",
                        engine, ", ".join(missing))
            continue
        cur.execute("INSERT INTO connections (name, type, config, is_default) VALUES (%s, %s, %s, true)",
                    (_name(meta, engine), engine, json.dumps(seal_config(_config(meta, merged)))))
        done.append((engine, "created"))
    return done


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
    used_stored = False
    if not _has(merged.get("password")) or merged.get("password") == MASK:
        merged.pop("password", None)
        old = found[1].get("password") if found else None
        if not _has(old) and stored_secret:
            old = stored_secret()
            used_stored = _has(old)
        if _has(old):
            merged["password"] = old
    return {"type": engine, "id": str(found[0]) if found else None,
            "config": seal_config(_config(meta, merged)),
            "missing": missing_required(meta, merged),
            # The password came from stored_secret, not the form or the
            # connection: the caller may retry without it if it fails.
            "used_stored_secret": used_stored}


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
