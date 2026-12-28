"""B294 (v0.10.0.3): plugin → nousviz_query grant management.

Centralizes the "plugin tables must be readable by the read-only query
role" guarantee that the fusion sandbox depends on. Replaces the
f-string inline grant block previously in routes/plugins.py with an
identifier-safe, idempotent, unconditional helper that runs on every
plugin install + Update — closing the gap where Update on a plugin
with no new migrations (e.g. B285's stale-tracking-row scenario) used
to skip the grant block entirely.

Pairs with the fusion save/publish pre-flight check in routes/fusions.py
which surfaces missing grants as actionable 422s instead of silent
`InsufficientPrivilege` at execute time.
"""

from __future__ import annotations

import logging
from typing import Optional

import yaml
from psycopg2 import sql as pg_sql

from ..db import get_pg_conn

logger = logging.getLogger(__name__)


def ensure_plugin_query_grants(plugin_id: str, *, conn=None) -> list[str]:
    """Grant SELECT on every table declared in the plugin's manifest
    `databases.postgres.tables[]` to `nousviz_query`. Idempotent —
    Postgres ignores re-grants, so re-running is a no-op.

    Returns the list of tables for which a GRANT was attempted (the
    full manifest list, modulo skips for non-string entries). Doesn't
    return only-newly-granted tables because GRANT is idempotent and
    we don't have a cheap way to introspect prior state without an
    extra round trip per table — the audit log treats this as
    informational.

    `conn` lets callers batch this with other DB work; when None, a
    short-lived connection is opened.
    """
    from ..routes.plugins import INSTALLED_DIR  # late import — avoids circular
    manifest_path = INSTALLED_DIR / plugin_id / "plugin.yaml"
    if not manifest_path.exists():
        return []
    try:
        with open(manifest_path) as f:
            manifest = yaml.safe_load(f) or {}
    except Exception as exc:
        logger.warning(f"plugin_grants: could not read manifest for {plugin_id} — {exc}")
        return []
    tables = (manifest.get("databases") or {}).get("postgres", {}).get("tables") or []
    tables = [t for t in tables if isinstance(t, str)]
    if not tables:
        return []

    def _do_grant(c) -> list[str]:
        cur = c.cursor()
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'nousviz_query'")
        if not cur.fetchone():
            logger.warning(
                f"plugin_grants: nousviz_query role missing; cannot grant for {plugin_id}"
            )
            return []
        granted: list[str] = []
        for table in tables:
            try:
                cur.execute(
                    pg_sql.SQL("GRANT SELECT ON {schema}.{table} TO nousviz_query").format(
                        schema=pg_sql.Identifier("public"),
                        table=pg_sql.Identifier(table),
                    )
                )
                granted.append(table)
            except Exception as exc:
                logger.warning(
                    f"plugin_grants: GRANT failed on {plugin_id}.{table} — {exc}"
                )
        c.commit()
        return granted

    if conn is not None:
        return _do_grant(conn)
    with get_pg_conn() as own_conn:
        return _do_grant(own_conn)


def check_table_grants(tables: list[str], *, conn=None) -> dict[str, bool]:
    """For each table name (assumed to live in schema `public`), return
    whether `nousviz_query` has SELECT privilege.

    Returns a `{table: bool}` dict. Tables that don't exist in
    `pg_class` and tables where the privilege query errors both map
    to `False` — caller treats either as "needs attention" and
    surfaces the same actionable message.
    """
    if not tables:
        return {}

    def _do_check(c) -> dict[str, bool]:
        cur = c.cursor()
        result: dict[str, bool] = {}
        for table in tables:
            try:
                cur.execute(
                    "SELECT has_table_privilege('nousviz_query', %s, 'SELECT')",
                    (f"public.{table}",),
                )
                row = cur.fetchone()
                result[table] = bool(row and row[0])
            except Exception:
                result[table] = False
        return result

    if conn is not None:
        return _do_check(conn)
    with get_pg_conn() as own_conn:
        return _do_check(own_conn)


# B354: schemas outside `public` that the app role owns hold data loaded
# next to NousViz (a demo or ETL schema), never core tables. Signed-in
# /api/query runs as nousviz_query, so these must be readable by it for
# saved dashboards to keep working. Migration 085 granted the schemas that
# existed then; this repeats it at startup for schemas created since.
_DATA_SCHEMAS_SQL = """
    SELECT n.nspname
    FROM pg_namespace n
    WHERE n.nspowner = (SELECT oid FROM pg_roles WHERE rolname = current_user)
      AND n.nspname <> 'public'
      AND n.nspname <> 'information_schema'
      AND n.nspname NOT LIKE 'pg\\_%'
      AND NOT has_schema_privilege('nousviz_query', n.oid, 'USAGE')
      -- A superuser's own schemas are extension/admin schemas, not data.
      AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user)
"""


def ensure_data_schema_grants(*, conn=None) -> list[str]:
    """Grant nousviz_query read access to data schemas it can't use yet.

    Returns the schemas granted. Off with NOUSVIZ_QUERY_DATA_SCHEMAS=off.
    Never raises: a failure is logged and the API starts anyway (the
    schema then stays unreadable to /api/query, which is the safe side).
    """
    import os
    if os.environ.get("NOUSVIZ_QUERY_DATA_SCHEMAS", "auto").strip().lower() in ("off", "false", "0", "no"):
        return []

    def _do(c) -> list[str]:
        cur = c.cursor()
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'nousviz_query'")
        if not cur.fetchone():
            return []
        cur.execute(_DATA_SCHEMAS_SQL)
        granted: list[str] = []
        for (schema,) in cur.fetchall():
            ident = pg_sql.Identifier(schema)
            try:
                cur.execute(pg_sql.SQL("GRANT USAGE ON SCHEMA {} TO nousviz_query").format(ident))
                cur.execute(pg_sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO nousviz_query").format(ident))
                cur.execute(pg_sql.SQL(
                    "ALTER DEFAULT PRIVILEGES IN SCHEMA {} GRANT SELECT ON TABLES TO nousviz_query"
                ).format(ident))
                granted.append(schema)
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"plugin_grants: could not grant read on schema {schema} — {exc}")
                c.rollback()
        c.commit()
        if granted:
            logger.info(f"plugin_grants: nousviz_query can now read data schemas {granted}")
        return granted

    try:
        if conn is not None:
            return _do(conn)
        with get_pg_conn() as own_conn:
            return _do(own_conn)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"plugin_grants: data schema grants skipped — {exc}")
        return []


# ── B359: the AI query role ─────────────────────────────────────────────
#
# SQL from AI apps runs as nousviz_ai (migration 088). Its grants are the
# AI view of plugin data: every table a plugin declares, minus what the
# plugin's `ai:` block hides. A table with hidden columns gets column
# grants for the other columns only, so Postgres refuses any query that
# touches a hidden column, however it is written (SELECT *, a filter, a
# UNION, a whole-row reference). Who may use which plugin is checked per
# request on top of this (user_sql.check_relations).

AI_ROLE = "nousviz_ai"
ALL_COLUMNS = "all"


def plan_ai_grants(manifest: dict, table_columns: dict[str, list[str]]) -> dict[str, object]:
    """{table: ALL_COLUMNS | [columns] | None} for nousviz_ai.

    `table_columns` holds the plugin's existing tables and their columns;
    declared tables that don't exist are left out. None means no grant:
    the plugin is a utility or rules itself out (`ai.allowed: false`, or a
    malformed `ai:` block), or the table is in `exclude_tables`. Columns
    added later get no grant until the next sync: hidden, the safe side."""
    from ..ai.policy import parse_ai_block
    tables = (manifest.get("databases") or {}).get("postgres", {}).get("tables") or []
    policy = parse_ai_block(manifest.get("ai"))
    offered = manifest.get("type") != "utility" and policy.allowed
    plan: dict[str, object] = {}
    for table in tables:
        if not isinstance(table, str) or table not in table_columns:
            continue
        if not offered or table in policy.exclude_tables:
            plan[table] = None
            continue
        hidden = policy.exclude_columns.get(table)
        if hidden:
            visible = [c for c in table_columns[table] if c not in hidden]
            plan[table] = visible or None
        else:
            plan[table] = ALL_COLUMNS
    return plan


def unknown_ai_names(manifest: dict, table_columns: dict[str, list[str]]) -> list[str]:
    """Tables and columns the `ai:` block hides that don't exist, as "table"
    or "table.column": most likely typos, and they hide nothing.

    `table_columns` holds the existing tables among those the plugin declares
    or the block names. A declared table that doesn't exist yet is no typo."""
    from ..ai.policy import parse_ai_block
    policy = parse_ai_block(manifest.get("ai"))
    declared = (manifest.get("databases") or {}).get("postgres", {}).get("tables") or []
    unknown = [t for t in policy.exclude_tables | set(policy.exclude_columns)
               if t not in table_columns and t not in declared]
    unknown += [f"{t}.{c}" for t, hidden in policy.exclude_columns.items() if t in table_columns
                for c in hidden if c not in table_columns[t]]
    return sorted(unknown)


def _read_manifest(plugin_id: str) -> Optional[dict]:
    from ..routes.plugins import INSTALLED_DIR  # late import — avoids circular
    path = INSTALLED_DIR / plugin_id / "plugin.yaml"
    if not path.exists():
        return None
    try:
        with open(path) as f:
            data = yaml.safe_load(f) or {}
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"plugin_grants: could not read manifest for {plugin_id} — {exc}")
        return None
    return data if isinstance(data, dict) else None


def _report_bad_ai_block(plugin_id: str, manifest: dict) -> None:
    """A malformed `ai:` block hides the whole plugin from AI (fail closed).
    Say so in System → Logs, or its author would never find out why."""
    from ..ai.policy import parse_ai_block
    error = parse_ai_block(manifest.get("ai")).error
    if not error:
        return
    logger.warning(f"plugin_grants: {plugin_id} has an invalid ai: block ({error}); hidden from AI")
    from ..log_events import log_job_event
    log_job_event("warning", f"{plugin_id}: the ai: block in plugin.yaml is invalid ({error}), so AI apps "
                  "can't read this plugin. Fix the block and update the plugin.",
                  {"error": error}, source="ai", plugin_id=plugin_id)


def _report_unknown_ai_names(plugin_id: str, unknown: list[str]) -> None:
    """A misspelled name leaves the real data readable by AI. Say so in
    System → Logs: nothing else would show it."""
    if not unknown:
        return
    names = ", ".join(unknown)
    logger.warning(f"plugin_grants: {plugin_id}'s ai: block names what doesn't exist: {names}")
    from ..log_events import log_job_event
    log_job_event("warning", f"{plugin_id}: the ai: block in plugin.yaml hides {names}, which doesn't exist in "
                  "NousViz's Postgres. If a name is misspelled, AI apps can still read the real one. Correct "
                  "the block and update the plugin.",
                  {"unknown": unknown}, source="ai", plugin_id=plugin_id)


def ensure_plugin_ai_grants(plugin_id: str, *, conn=None) -> dict[str, object]:
    """Make nousviz_ai's grants on `plugin_id`'s tables match its `ai:` block.

    Each table's grants are revoked and granted again in one transaction,
    so a column or table that became hidden loses its grant. Returns the
    plan applied ({} when there is nothing to do, the role is missing or
    the sync failed: then the previous grants stay)."""
    manifest = _read_manifest(plugin_id)
    if not manifest:
        return {}
    _report_bad_ai_block(plugin_id, manifest)
    declared = [t for t in (manifest.get("databases") or {}).get("postgres", {}).get("tables") or []
                if isinstance(t, str)]
    if not declared:
        return {}
    from ..ai.policy import parse_ai_block
    policy = parse_ai_block(manifest.get("ai"))
    looked_up = sorted({*declared, *policy.exclude_tables, *policy.exclude_columns})

    def _do(c) -> dict[str, object]:
        cur = c.cursor()
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (AI_ROLE,))
        if not cur.fetchone():
            logger.warning(f"plugin_grants: {AI_ROLE} role missing (migration 088); AI can't read plugin data")
            return {}
        cur.execute(
            "SELECT table_name::text, array_agg(column_name::text ORDER BY ordinal_position) "
            "FROM information_schema.columns WHERE table_schema = 'public' AND table_name = ANY(%s) "
            "GROUP BY 1", (looked_up,))
        table_columns = {r[0]: list(r[1]) for r in cur.fetchall()}
        _report_unknown_ai_names(plugin_id, unknown_ai_names(manifest, table_columns))
        plan = plan_ai_grants(manifest, table_columns)
        role = pg_sql.Identifier(AI_ROLE)
        try:
            for table, grant in plan.items():
                ident = pg_sql.SQL("{}.{}").format(pg_sql.Identifier("public"), pg_sql.Identifier(table))
                # Revoking a table privilege also revokes its column privileges.
                cur.execute(pg_sql.SQL("REVOKE ALL ON {} FROM {}").format(ident, role))
                if grant == ALL_COLUMNS:
                    cur.execute(pg_sql.SQL("GRANT SELECT ON {} TO {}").format(ident, role))
                elif grant:
                    cols = pg_sql.SQL(", ").join(pg_sql.Identifier(col) for col in grant)
                    cur.execute(pg_sql.SQL("GRANT SELECT ({}) ON {} TO {}").format(cols, ident, role))
            c.commit()
        except Exception as exc:  # noqa: BLE001
            c.rollback()
            logger.warning(f"plugin_grants: AI grants for {plugin_id} not updated — {exc}")
            return {}
        return plan

    try:
        if conn is not None:
            return _do(conn)
        with get_pg_conn() as own_conn:
            return _do(own_conn)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"plugin_grants: AI grants for {plugin_id} skipped — {exc}")
        return {}


def ensure_all_ai_grants() -> dict[str, dict[str, object]]:
    """ensure_plugin_ai_grants for every installed plugin (server start)."""
    from ..routes.plugins import INSTALLED_DIR  # late import — avoids circular
    out: dict[str, dict[str, object]] = {}
    if not INSTALLED_DIR.is_dir():
        return out
    for path in sorted(INSTALLED_DIR.iterdir()):
        if (path / "plugin.yaml").exists():
            plan = ensure_plugin_ai_grants(path.name)
            if plan:
                out[path.name] = plan
    return out
