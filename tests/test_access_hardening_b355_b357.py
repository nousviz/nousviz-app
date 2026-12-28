"""B355 / B356 / B357: per-user plugin access everywhere, user management
and API keys, dashboard owners and the dashboard list.

B355  Plugin allowlists (B305) were only enforced in the catalog, the plugin
      list and Postgres /api/query. Alerts, insights, annotations and every
      /api/plugins/<slug>/* route ignored them; the allowlist lookup failed
      open; alert sources offered internal tables and connections to viewers.
B356  PATCH /api/auth/users/{id} let an admin demote or deactivate another
      admin (bypassing users.manage_admins) or themselves; deactivating a
      user left their API key working; viewers could list API keys and see
      12 characters of the GitHub token.
B357  request.state.user_id was never set, so dashboards were saved without
      an owner; the dashboard list ignored per-dashboard ACLs.

No live database: fakes stand in for connections and users.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import apps.api.src.rbac as rbac  # noqa: E402
import apps.api.src.rbac.plugin_visibility as pv  # noqa: E402
from apps.api.src.rbac.plugin_visibility import DataAccess  # noqa: E402

VIEWER = DataAccess("u1", "viewer", frozenset({"mailgun-analytics"}))
ADMIN = DataAccess("u2", "admin", None)
OPEN = DataAccess(None, None, None, open_mode=True)


# ── B355: the allowlist and DataAccess ───────────────────────────────

def test_allowlist_lookup_fails_closed(monkeypatch):
    def boom():
        raise RuntimeError("db down")
    monkeypatch.setattr(pv, "get_pg_conn", boom)
    assert pv.allowed_plugin_slugs_for_user("u1", "viewer") == set()
    # Admins never consult the table.
    assert pv.allowed_plugin_slugs_for_user("u2", "admin") is None


def test_data_access_plugin_rules(monkeypatch):
    monkeypatch.setattr(pv, "_is_utility_plugin", lambda slug: slug == "webhooks")
    assert VIEWER.can_access_plugin("mailgun-analytics")
    assert not VIEWER.can_access_plugin("hubspot-analytics")
    assert VIEWER.can_access_plugin("webhooks")          # utilities always pass
    assert VIEWER.can_access_plugin("core") and VIEWER.can_access_plugin(None)
    assert ADMIN.can_access_plugin("hubspot-analytics")
    assert ADMIN.is_admin and OPEN.is_admin and not VIEWER.is_admin


def test_data_access_without_a_user(monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    assert pv.data_access(None) == DataAccess(None, None, frozenset())
    monkeypatch.setenv("AUTH_REQUIRED", "false")
    assert pv.data_access(None).open_mode is True


# ── B355: /api/plugins/<slug>/* in the middleware ────────────────────

def _req(path="/api/plugins/hubspot-analytics/deals", method="GET"):
    return SimpleNamespace(url=SimpleNamespace(path=path), method=method, headers={}, state=SimpleNamespace())


@pytest.fixture
def mw(monkeypatch):
    import apps.api.src.middleware.auth as auth_mw
    import apps.api.src.routes.auth as auth_routes
    users = {"viewer": {"id": "u1", "role": "viewer"}, "admin": {"id": "u2", "role": "admin"}}
    state = {"user": users["viewer"]}

    def get_me(request):
        if state["user"] is None:
            raise HTTPException(401, "Not authenticated")
        return state["user"]

    monkeypatch.setattr(auth_routes, "get_me", get_me)
    monkeypatch.setattr(pv, "user_can_access_plugin",
                        lambda uid, role, slug: role == "admin" or slug == "mailgun-analytics")
    monkeypatch.setattr(pv, "_is_utility_plugin", lambda slug: slug == "webhooks")
    return SimpleNamespace(mod=auth_mw, state=state, users=users)


def test_restricted_user_gets_404_on_other_plugins_routes(mw):
    res = mw.mod._plugin_access_denied(_req(), "/api/plugins/hubspot-analytics/deals")
    assert res is not None and res.status_code == 404
    # Core routes under the same prefix are covered too.
    assert mw.mod._plugin_access_denied(_req(), "/api/plugins/hubspot-analytics/sync").status_code == 404


def test_core_actions_the_role_lacks_say_permission_denied(mw, monkeypatch):
    # Marketplace actions on a plugin outside the allowlist: the viewer
    # can't install anything, so they get the same 403 as for any plugin,
    # not a 404 the marketplace shows as broken.
    import apps.api.src.rbac as rbac_pkg
    import apps.api.src.rbac.permissions as perms
    monkeypatch.setitem(rbac_pkg.ROUTE_PERMISSIONS, ("POST", "/api/plugins/{plugin_id}/install"), "plugins.install")
    monkeypatch.setitem(rbac_pkg.ROUTE_PERMISSIONS, ("GET", "/api/plugins/{plugin_id}/logs"), "plugins.read")
    monkeypatch.setattr(perms, "role_has_permission", lambda role, perm: perm == "plugins.read")
    path = "/api/plugins/hubspot-analytics/install"
    res = mw.mod._plugin_access_denied(_req(path, "POST"), path)
    assert res.status_code == 403 and b"plugins.install" in res.body
    # A route the role could use stays hidden.
    path = "/api/plugins/hubspot-analytics/logs"
    assert mw.mod._plugin_access_denied(_req(path), path).status_code == 404
    # Plugin-shipped routes are never matched as core templates.
    assert mw.mod._core_plugin_route_permission("GET", "/api/plugins/hubspot-analytics/deals") is None


@pytest.mark.parametrize("path", [
    "/api/plugins/mailgun-analytics/daily",   # in the allowlist
    "/api/plugins/webhooks/endpoints",         # utility
    "/api/plugins/audit-log",                  # reserved core path
    "/api/plugins/updates",
    "/api/plugins",                            # list (filtered elsewhere)
    "/api/catalog/plugins/hubspot-analytics",  # not under /api/plugins/
])
def test_allowed_paths_pass(mw, path):
    assert mw.mod._plugin_access_denied(_req(path), path) is None


def test_admin_and_unresolved_users_pass(mw):
    mw.state["user"] = mw.users["admin"]
    assert mw.mod._plugin_access_denied(_req(), "/api/plugins/hubspot-analytics/deals") is None
    # No session user (e.g. the admin-proxy cookie): left to the checks
    # that already apply to that path.
    mw.state["user"] = None
    assert mw.mod._plugin_access_denied(_req(), "/api/plugins/hubspot-analytics/deals") is None


# ── B355: alerts ─────────────────────────────────────────────────────

@pytest.fixture
def alerts(monkeypatch):
    from apps.api.src import catalog
    from apps.api.src.routes import alerts as mod
    monkeypatch.setattr(catalog, "_build_plugin_ownership_map",
                        lambda: {"mg_daily": "mailgun-analytics", "hubspot_deals": "hubspot-analytics"})
    monkeypatch.setattr(pv, "_is_utility_plugin", lambda slug: False)
    monkeypatch.setattr("apps.api.src.rbac.permissions.role_has_permission",
                        lambda role, perm: role in ("admin", "superadmin"))
    return mod


def test_alert_sources_follow_plugin_access(alerts):
    d = alerts._source_denial
    assert d(VIEWER, source_kind="table", plugin_id="core", table="mg_daily", connection_id=None) is None
    assert d(VIEWER, source_kind="table", plugin_id="core", table="hubspot_deals", connection_id=None) == "Not found"
    assert d(VIEWER, source_kind="plugin_dataset", plugin_id="hubspot-analytics", table="x", connection_id=None) == "Not found"
    assert d(VIEWER, source_kind="plugin_query", plugin_id="mailgun-analytics", table="", connection_id=None) is None


def test_internal_tables_and_connections_are_for_admins(alerts):
    d = alerts._source_denial
    assert "only admins" in d(VIEWER, source_kind="table", plugin_id="core", table="auth_audit", connection_id=None)
    assert d(ADMIN, source_kind="table", plugin_id="core", table="auth_audit", connection_id=None) is None
    assert "plugins.configure" in d(VIEWER, source_kind="connection_table", plugin_id="core", table="t",
                                    connection_id="c1")
    assert d(ADMIN, source_kind="connection_table", plugin_id="core", table="t", connection_id="c1") is None


def test_alert_list_hides_rules_on_hidden_plugins(alerts, monkeypatch):
    rows = [
        {"id": "1", "plugin_id": "mailgun-analytics", "source_kind": "plugin_dataset", "dataset": "daily"},
        {"id": "2", "plugin_id": "hubspot-analytics", "source_kind": "plugin_dataset", "dataset": "deals"},
        {"id": "3", "plugin_id": "core", "source_kind": "table", "dataset": "auth_audit"},
    ]

    class Cur:
        description = None
        def execute(self, sql, params=None):
            pass

    class Conn:
        def cursor(self):
            return Cur()
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    monkeypatch.setattr(alerts, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(alerts, "rows_as_dicts", lambda cur: [dict(r) for r in rows])
    monkeypatch.setattr(alerts, "_serialize_alert", lambda a: None)
    monkeypatch.setattr(alerts, "data_access", lambda request: VIEWER)
    out = asyncio.run(alerts.list_alerts(request=None))
    assert [a["id"] for a in out["alerts"]] == ["1"]


def test_stored_rule_on_hidden_plugin_is_404(alerts):
    with pytest.raises(HTTPException) as exc:
        alerts._require_rule(VIEWER, {"plugin_id": "hubspot-analytics", "source_kind": "plugin_dataset"})
    assert exc.value.status_code == 404


# ── B355: insights and annotations ───────────────────────────────────

def test_insights_only_from_visible_plugins(monkeypatch):
    from apps.api.src.routes import insights as mod
    monkeypatch.setattr(mod, "_run_yaml_insights", lambda: [
        {"plugin": "mailgun-analytics", "severity": "info"}, {"plugin": "hubspot-analytics", "severity": "critical"},
    ])
    monkeypatch.setattr(mod, "_run_plugin_insights", lambda: [])
    monkeypatch.setattr(mod, "data_access", lambda request: VIEWER)
    monkeypatch.setattr(pv, "_is_utility_plugin", lambda slug: False)
    out = mod.get_insights(limit=20, request=None)
    assert [i["plugin"] for i in out["insights"]] == ["mailgun-analytics"] and out["total"] == 1


def test_annotation_on_hidden_plugin_is_404(monkeypatch):
    from apps.api.src.routes import annotations as mod
    monkeypatch.setattr(mod, "data_access", lambda request: VIEWER)
    monkeypatch.setattr(pv, "_is_utility_plugin", lambda slug: False)

    class Cur:
        def __init__(self, live, snap):
            self.live, self.snap, self.last = live, snap, None
        def execute(self, sql, params=None):
            self.last = self.live if "FROM annotations" in sql else self.snap
        def fetchone(self):
            return self.last

    with pytest.raises(HTTPException) as exc:
        mod._require_annotation_access(Cur(("hubspot-analytics",), None), "a1", None)
    assert exc.value.status_code == 404
    # Deleted annotation: the plugin comes from its history snapshot.
    with pytest.raises(HTTPException):
        mod._require_annotation_access(Cur(None, ("hubspot-analytics",)), "a1", None)
    mod._require_annotation_access(Cur(("mailgun-analytics",), None), "a1", None)
    mod._require_annotation_access(Cur(None, None), "missing", None)   # handler's own 404 applies


# ── B356: user changes ───────────────────────────────────────────────

@pytest.fixture
def users(monkeypatch):
    from apps.api.src.routes import auth as mod
    perms = {"superadmin": {"users.manage_admins"}}
    monkeypatch.setattr(rbac, "role_has_permission", lambda role, perm: perm in perms.get(role, set()))
    monkeypatch.setattr(mod, "_role_exists", lambda role: role in ("viewer", "analyst", "admin", "superadmin", "ops"))
    monkeypatch.setattr(rbac, "role_rank",
                        lambda role: {"viewer": 1, "analyst": 2, "admin": 3, "superadmin": 4, "ops": 2}.get(role, 0))
    return mod


ADMIN_U = {"id": "a", "role": "admin"}
SUPER_U = {"id": "s", "role": "superadmin"}


@pytest.mark.parametrize("actor,target,updates,status", [
    (ADMIN_U, {"id": "a", "role": "admin"}, {"role": "viewer"}, 400),          # self
    (ADMIN_U, {"id": "a", "role": "admin"}, {"is_active": False}, 400),        # self
    (ADMIN_U, {"id": "b", "role": "admin"}, {"role": "viewer"}, 403),          # peer admin
    (ADMIN_U, {"id": "b", "role": "admin"}, {"is_active": False}, 403),
    (ADMIN_U, {"id": "b", "role": "admin"}, {"name": "Renamed"}, 403),        # peer admin's name
    (ADMIN_U, {"id": "s", "role": "superadmin"}, {"name": "Renamed"}, 403),
    (ADMIN_U, {"id": "c", "role": "viewer"}, {"role": "superadmin"}, 403),
    (ADMIN_U, {"id": "c", "role": "viewer"}, {"role": "wizard"}, 400),         # unknown role
])
def test_user_changes_refused(users, actor, target, updates, status):
    with pytest.raises(HTTPException) as exc:
        users._check_user_change(actor, target, updates)
    assert exc.value.status_code == status


@pytest.mark.parametrize("actor,target,updates", [
    (ADMIN_U, {"id": "c", "role": "viewer"}, {"role": "analyst"}),
    (ADMIN_U, {"id": "c", "role": "analyst"}, {"role": "ops"}),               # custom role
    (ADMIN_U, {"id": "c", "role": "analyst"}, {"is_active": False}),
    (ADMIN_U, {"id": "c", "role": "analyst"}, {"role": "admin"}),             # same as invite allows
    (ADMIN_U, {"id": "a", "role": "admin"}, {"name": "New name"}),            # own name is fine
    (SUPER_U, {"id": "b", "role": "admin"}, {"role": "viewer"}),
    (SUPER_U, {"id": "c", "role": "admin"}, {"role": "superadmin"}),
    (SUPER_U, {"id": "b", "role": "admin"}, {"name": "New name"}),
    (ADMIN_U, {"id": "c", "role": "viewer"}, {"name": "New name"}),
])
def test_user_changes_allowed(users, actor, target, updates):
    users._check_user_change(actor, target, updates)


def test_deactivation_ends_sessions_and_revokes_keys(users):
    seen = []
    cur = SimpleNamespace(execute=lambda sql, params=None: seen.append((sql, params)),
                          fetchall=lambda: [("g1",)], fetchone=lambda: ("g1",))
    users._end_user_access(cur, "u9")
    sql = " ".join(s for s, _ in seen)
    assert "UPDATE user_sessions SET expires_at = now()" in sql
    assert ("UPDATE api_keys SET revoked_at = now() WHERE name = %s AND revoked_at IS NULL", ("user:u9",)) in seen
    assert "UPDATE users SET api_key = NULL" in sql
    # B358: their AI apps and access keys are disconnected too.
    assert "UPDATE ai_oauth_grants SET revoked_at = now()" in sql and "UPDATE ai_oauth_tokens SET revoked_at = now()" in sql
    assert "UPDATE api_keys SET revoked_at = now() WHERE user_id = %s::uuid" in sql   # their own API keys


def test_per_user_key_needs_an_active_user(monkeypatch):
    import apps.api.src.middleware.auth as auth_mw
    import apps.api.src.db as db
    seen = []

    class Cur:
        def execute(self, sql, params=None):
            seen.append(sql)
        def fetchone(self):
            return None

    class Conn:
        def cursor(self):
            return Cur()
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    monkeypatch.setattr(db, "get_pg_conn", lambda: Conn())
    assert auth_mw._verify_api_key("nv_x") is None
    assert "u.is_active" in seen[0] and "'user:' || u.id::text = k.name" in seen[0]


def test_api_keys_list_only_your_own_and_shared_keys_only_for_admins(monkeypatch):
    # B356 made the list admin-only. B358: everyone manages their own keys
    # (AI apps); shared keys (X-API-Key) are still listed only for admins.
    import asyncio
    from types import SimpleNamespace as NS
    from apps.api.src.routes import settings
    seen = []

    class Cur:
        def execute(self, sql, params=None):
            seen.append((sql, params))

        def fetchall(self):
            return []

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return Cur()

    monkeypatch.setattr(settings, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(settings, "_require_auth", lambda request: None)
    monkeypatch.setattr(settings, "get_me", lambda request: {"id": "u7", "role": "analyst"})
    asyncio.run(settings.list_api_keys(NS(headers={}), None))
    sql, params = seen[-1]
    assert "user_id::text = %s" in sql and "user_id IS NULL AND %s" in sql
    assert params == ("u7", False)                        # analyst: own keys, no shared ones
    monkeypatch.setattr(settings, "get_me", lambda request: {"id": "u1", "role": "admin"})
    asyncio.run(settings.list_api_keys(NS(headers={}), None))
    assert seen[-1][1] == ("u1", True)


def test_only_admins_create_shared_api_keys(monkeypatch):
    import asyncio
    from types import SimpleNamespace as NS
    from fastapi import HTTPException
    from apps.api.src.routes import settings
    monkeypatch.setattr(settings, "_ensure_api_keys_table", lambda: None)
    monkeypatch.setattr(settings, "get_me", lambda request: {"id": "u7", "role": "analyst"})
    with pytest.raises(HTTPException) as e:
        asyncio.run(settings.create_api_key(settings.CreateKeyRequest(name="script", shared=True), NS(headers={}), None))
    assert e.value.status_code == 403


def test_github_token_preview_shows_only_the_end(monkeypatch):
    from apps.api.src.routes import settings
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_abcdefghijklmnopqrstuvwxyz0123456789")
    monkeypatch.setattr(settings, "_require_auth", lambda request: None)
    out = asyncio.run(settings.get_git_settings(request=None))
    assert out["github_token_preview"] == "…6789"


# ── B357: dashboards ─────────────────────────────────────────────────

def test_dashboard_list_follows_dashboard_acls(monkeypatch):
    from apps.api.src.routes import dashboards as mod
    import apps.api.src.rbac.resource_acls as acls

    class Cur:
        description = [("slug",), ("name",)]
        def execute(self, sql, params=None):
            pass
        def fetchall(self):
            return [("open", "Open"), ("secret", "Secret")]

    class Conn:
        def cursor(self):
            return Cur()
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    monkeypatch.setattr(mod, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(mod, "_serialize", lambda d: d)
    monkeypatch.setattr(mod, "_current_user", lambda request: {"id": "u1", "role": "viewer"})
    monkeypatch.setattr(acls, "check_resource_access", lambda user, perm, rtype, rid: rid == "open")
    monkeypatch.setattr(acls, "get_default_policy", lambda rtype: "deny")
    assert [d["slug"] for d in mod.list_dashboards(request=None)["dashboards"]] == ["open"]
    # Open by default: the role's dashboards.read opens every one, with no
    # per-dashboard lookups.
    monkeypatch.setattr(acls, "get_default_policy", lambda rtype: "allow")
    monkeypatch.setattr(acls, "check_resource_access", lambda *a: pytest.fail("looked up one by one"))
    assert len(mod.list_dashboards(request=None)["dashboards"]) == 2
    # No signed-in user (development): unfiltered.
    monkeypatch.setattr(mod, "_current_user", lambda request: None)
    assert len(mod.list_dashboards(request=None)["dashboards"]) == 2


def test_new_dashboards_record_their_creator(monkeypatch):
    from apps.api.src.routes import dashboards as mod
    inserted = {}

    class Cur:
        def execute(self, sql, params=None):
            if sql.lstrip().startswith("INSERT"):
                inserted["created_by"] = params[-1]
        def fetchone(self):
            return tuple(None for _ in mod.COLS)

    class Conn:
        def cursor(self):
            return Cur()
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    monkeypatch.setattr(mod, "get_pg_conn", lambda: Conn())
    monkeypatch.setattr(mod, "_unique_slug", lambda cur, s: s)
    monkeypatch.setattr(mod, "_serialize", lambda d: d)
    monkeypatch.setattr(mod, "_current_user", lambda request: {"id": "u42"})
    req = SimpleNamespace(state=SimpleNamespace())
    mod.create_dashboard(mod.DashboardCreate(name="X"), request=req)
    assert inserted["created_by"] == "u42"
    # The middleware's request.state.user_id wins when set.
    req.state.user_id = "u7"
    mod.create_dashboard(mod.DashboardCreate(name="Y"), request=req)
    assert inserted["created_by"] == "u7"


# ── B354: data schema grants at startup ──────────────────────────────

def test_data_schema_grants(monkeypatch):
    from apps.api.src.services import plugin_grants
    seen = []

    class Cur:
        def __init__(self):
            self.rows = []
        def execute(self, sql, params=None):
            text = sql if isinstance(sql, str) else sql.as_string(None) if hasattr(sql, "as_string") else str(sql)
            seen.append(text)
            if "pg_roles" in text and "nousviz_query" in text and "nspowner" not in text:
                self.rows = [(1,)]
            elif "nspowner" in text:
                self.rows = [("affiliate_demo",)]
        def fetchone(self):
            return self.rows[0] if self.rows else None
        def fetchall(self):
            return self.rows

    cur = Cur()
    conn = SimpleNamespace(cursor=lambda: cur, commit=lambda: None, rollback=lambda: None)
    monkeypatch.setattr(plugin_grants.pg_sql.Composed, "as_string", lambda self, ctx: repr(self))
    assert plugin_grants.ensure_data_schema_grants(conn=conn) == ["affiliate_demo"]
    joined = " ".join(seen)
    assert "GRANT USAGE ON SCHEMA" in joined and "ALTER DEFAULT PRIVILEGES" in joined
    assert "has_schema_privilege('nousviz_query'" in joined     # only schemas not yet granted

    monkeypatch.setenv("NOUSVIZ_QUERY_DATA_SCHEMAS", "off")
    assert plugin_grants.ensure_data_schema_grants(conn=conn) == []
