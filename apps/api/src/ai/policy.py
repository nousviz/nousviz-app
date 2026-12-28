"""Who has AI access and what AI may see (B358).

An AI app acting for a person sees a plugin only when all of these hold:

1. the person has AI access: their role holds ``mcp.use``, or a superadmin
   turned it on for them (``users.ai_access``);
2. the plugin is one of those a superadmin picked for their AI
   (``users.ai_plugins``; empty = none, NULL = all, including plugins
   installed later);
3. the person may use the plugin (their B305 plugin access);
4. the plugin's author allowed it (``ai: {allowed: true}`` in plugin.yaml;
   a plugin that doesn't say so is never offered) and it isn't a utility
   plugin.

MySQL / ClickHouse connections work the same way: the person must be able
to query the connection (connection grants; admins always can) and it must
be picked for their AI (``users.ai_connections``).

Every check reads the user row the request was authenticated with:
changing anything takes effect on the next request, on every worker.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("nousviz.ai")

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


# ── Instance switch ──────────────────────────────────────────────────────

def mcp_enabled() -> bool:
    """MCP is on unless the operator turned it off (NOUSVIZ_MCP=off) or the
    edition's entitlement says no."""
    if os.environ.get("NOUSVIZ_MCP", "on").strip().lower() in ("off", "false", "0", "no"):
        return False
    try:
        from .. import hooks
        return bool(hooks.feature_enabled("mcp"))
    except Exception:  # noqa: BLE001 — no hook registry: community default
        return True


# ── AI access per person ─────────────────────────────────────────────────

def ai_access_by_role(user: Optional[dict]) -> bool:
    from ..rbac.permissions import role_has_permission
    return bool(user) and role_has_permission(user.get("role") or "", "mcp.use")


def has_ai_access(user: Optional[dict]) -> bool:
    """True when `user` is active and may use AI apps: their role holds
    mcp.use, or a superadmin turned it on for them."""
    if not user or user.get("is_active") is False or not mcp_enabled():
        return False
    return ai_access_by_role(user) or user.get("ai_access") is True


def _picked(value: Any) -> Optional[set[str]]:
    """users.ai_plugins / ai_connections: None = all, else the picked ids."""
    if value is None:
        return None
    if isinstance(value, (list, tuple, set, frozenset)):
        return {str(v) for v in value}
    return set()  # anything unexpected: nothing (fail closed)


# ── The optional `ai:` block in plugin.yaml ──────────────────────────────

@dataclass(frozen=True)
class PluginAiPolicy:
    """What a plugin's author allows AI to see: nothing, unless the block
    says ``allowed: true``.

    ```yaml
    ai:
      allowed: true                       # without this line: never offered
      exclude_tables: [hubspot_contacts]  # hidden from AI tools
      exclude_columns:
        hubspot_deals: [owner_email]
    ```
    A malformed block counts as ``allowed: false`` (fail closed); the
    grant sync reports it in System → Logs (source ai).
    """
    allowed: bool = False
    exclude_tables: frozenset[str] = frozenset()
    exclude_columns: dict[str, frozenset[str]] = field(default_factory=dict)
    error: Optional[str] = None


def parse_ai_block(block: Any) -> PluginAiPolicy:
    if block is None:
        return PluginAiPolicy()
    if not isinstance(block, dict):
        return PluginAiPolicy(allowed=False, error="`ai:` must be a mapping")
    unknown = set(block) - {"allowed", "exclude_tables", "exclude_columns"}
    if unknown:
        return PluginAiPolicy(allowed=False, error=f"`ai:` has unknown key(s) {sorted(unknown)}")
    allowed = block.get("allowed", False)
    if not isinstance(allowed, bool):
        return PluginAiPolicy(allowed=False, error="`ai.allowed` must be true or false")
    tables = block.get("exclude_tables") or []
    if not isinstance(tables, list) or not all(isinstance(t, str) and t for t in tables):
        return PluginAiPolicy(allowed=False, error="`ai.exclude_tables` must be a list of table names")
    columns = block.get("exclude_columns") or {}
    if not isinstance(columns, dict) or not all(
        isinstance(t, str) and isinstance(cols, list) and all(isinstance(c, str) and c for c in cols)
        for t, cols in columns.items()
    ):
        return PluginAiPolicy(allowed=False, error="`ai.exclude_columns` must map table names to lists of columns")
    return PluginAiPolicy(
        allowed=allowed,
        exclude_tables=frozenset(tables),
        exclude_columns={t: frozenset(cols) for t, cols in columns.items()},
    )


# slug -> (mtime of plugin.yaml, manifest). Re-read only when the file
# changes, so per-request checks don't parse YAML from disk every time.
_MANIFEST_CACHE: dict[str, tuple[float, dict]] = {}


def installed_manifest(slug: str) -> Optional[dict]:
    """plugin.yaml of an installed plugin, cached until the file changes."""
    if not SLUG_RE.match(slug or ""):
        return None
    from ..routes.plugins import _find_plugin_dir
    plugin_dir = _find_plugin_dir(slug, installed_only=True)
    if not plugin_dir:
        _MANIFEST_CACHE.pop(slug, None)
        return None
    path = Path(plugin_dir) / "plugin.yaml"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    cached = _MANIFEST_CACHE.get(slug)
    if cached and cached[0] == mtime:
        return cached[1]
    import yaml
    try:
        with open(path) as f:
            data = yaml.safe_load(f) or {}
    except Exception:  # noqa: BLE001
        logger.warning("ai: plugin.yaml of %s unreadable", slug, exc_info=True)
        return None
    if not isinstance(data, dict):
        return None
    _MANIFEST_CACHE[slug] = (mtime, data)
    return data


def plugin_ai_policy(slug: str) -> PluginAiPolicy:
    manifest = installed_manifest(slug)
    if manifest is None:
        return PluginAiPolicy(allowed=False, error="not installed")
    return parse_ai_block(manifest.get("ai"))


def installed_plugin_slugs() -> list[str]:
    from ..routes.plugins import _installed_slugs
    return sorted(s for s in _installed_slugs() if SLUG_RE.match(s))


def offerable_plugins() -> set[str]:
    """Installed, data-holding plugins whose author allows AI. Utility
    plugins (connectors such as mysql, clickhouse) hold no plugin data:
    their databases are reached through connections."""
    out = set()
    for slug in installed_plugin_slugs():
        manifest = installed_manifest(slug) or {}
        if manifest.get("type") == "utility":
            continue
        if parse_ai_block(manifest.get("ai")).allowed:
            out.add(slug)
    return out


# ── What AI may see for one person ───────────────────────────────────────

def plugins_user_can_use(user: dict) -> set[str]:
    """Plugins `user` may use that AI could be offered (rules 3-4 above)."""
    usable = offerable_plugins()
    from ..rbac.plugin_visibility import allowed_plugin_slugs_for_user, is_per_user_filter_enabled
    if is_per_user_filter_enabled():
        allowed = allowed_plugin_slugs_for_user(str(user.get("id") or ""), user.get("role") or "")
        if allowed is not None:
            usable &= set(allowed)
    return usable


def ai_plugins_for_user(user: dict) -> set[str]:
    """Plugins an AI app acting for `user` may see. Callers check
    has_ai_access first."""
    usable = plugins_user_can_use(user)
    picked = _picked(user.get("ai_plugins", []))
    return usable if picked is None else usable & picked


def ai_connections_for_user(user: dict) -> list[dict]:
    """MySQL / ClickHouse connections an AI app acting for `user` may query."""
    picked = _picked(user.get("ai_connections", []))
    if picked is not None and not picked:
        return []
    return [c for c in queryable_connections(user) if picked is None or c["id"] in picked]


# ── Connection grants (who may query an external connection) ─────────────

def is_connection_admin(user: Optional[dict]) -> bool:
    from ..rbac.permissions import role_has_permission
    return bool(user) and role_has_permission(user.get("role") or "", "plugins.configure")


def can_query_connection(user: Optional[dict], connection_id: str) -> bool:
    """Admins (plugins.configure) may query any connection. Everyone else
    needs a grant for themselves or their role (B358)."""
    if not user or not connection_id:
        return False
    if is_connection_admin(user):
        return True
    from .tokens import is_uuid
    if not is_uuid(connection_id):
        return False
    try:
        from ..db import get_pg_conn
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT 1 FROM connection_grants
                WHERE connection_id = %s::uuid
                  AND ((principal_type = 'user' AND principal = %s)
                       OR (principal_type = 'role' AND principal = %s))
                """,
                (str(connection_id), str(user.get("id") or ""), user.get("role") or ""),
            )
            return cur.fetchone() is not None
    except Exception:  # noqa: BLE001 — fail closed
        logger.warning("ai: connection grant lookup failed", exc_info=True)
        return False


def queryable_connections(user: dict) -> list[dict]:
    """Active external database connections `user` may query, in one query."""
    from ..db import get_pg_conn
    from ..query_drivers import DRIVERS
    engines = [e for e in DRIVERS if e != "postgres"]
    admin = is_connection_admin(user)
    try:
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT c.id::text, c.name, c.type FROM connections c
                WHERE c.type = ANY(%s) AND c.is_active IS NOT FALSE AND c.name NOT LIKE 'plugin:%%'
                  AND (%s OR EXISTS (
                        SELECT 1 FROM connection_grants g
                        WHERE g.connection_id = c.id
                          AND ((g.principal_type = 'user' AND g.principal = %s)
                               OR (g.principal_type = 'role' AND g.principal = %s))))
                ORDER BY c.type, c.is_default DESC, c.name
                """,
                (engines, admin, str(user.get("id") or ""), user.get("role") or ""),
            )
            rows = cur.fetchall()
    except Exception:  # noqa: BLE001 — fail closed
        logger.warning("ai: connections unreadable", exc_info=True)
        return []
    return [{"id": r[0], "name": r[1], "engine": r[2]} for r in rows]
