"""B247 (v0.9.10.6): tests for runtime per-plugin permission enforcement.

Mirrors what _auto_register_plugin_routes does: registers a
`plugin.<slug>.<level>` permission, registers the route, hits it
through the actual middleware via TestClient, and asserts that:
- A user holding the permission gets 200.
- A user not holding the permission gets 403 with a permission-deny detail.

These tests don't go through the live database — they monkey-patch
get_me to return synthetic identities. That keeps them fast (<0.1s)
and CI-runnable without a Postgres requirement.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def _build_test_app(slug: str, level: str) -> FastAPI:
    """Build a fresh FastAPI app with one plugin-style route registered
    under `plugin.<slug>.<level>`. Mirrors what the real loader does
    end-to-end so the middleware sees ROUTE_PERMISSIONS the same way
    it does in production.
    """
    from apps.api.src.middleware.auth import AuthMiddleware
    from apps.api.src.rbac import register_route
    from apps.api.src.rbac.plugin_permissions import register_all_plugin_levels

    register_all_plugin_levels(slug)

    app = FastAPI()
    app.add_middleware(AuthMiddleware)

    plugin_path = f"/api/plugins/{slug}/data"
    perm = f"plugin.{slug}.{level}"
    register_route("GET", plugin_path, perm)

    @app.get(plugin_path)
    def _handler():
        return {"ok": True, "slug": slug}

    return app


def _patch_get_me(monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    """Override routes.auth.get_me to return a synthetic user with the
    given role. The middleware reads role via get_me — patching this
    sidesteps the DB.
    """
    from apps.api.src import routes  # noqa: F401  — ensure routes pkg imported
    import apps.api.src.routes.auth as auth_mod
    import apps.api.src.middleware.auth as middleware_mod

    fake_user = {"id": "test-user", "role": role, "email": "test@example.com"}

    def _fake_get_me(request, *args, **kwargs):
        return fake_user

    monkeypatch.setattr(auth_mod, "get_me", _fake_get_me)
    # The middleware imports get_me lazily inside its helper —
    # we still need to patch the routes.auth attribute since that's
    # the import target.

    # Auth middleware also calls get_authenticated_identity to decide
    # whether the request is authenticated. Patch that to return a
    # truthy session marker so the rbac check actually runs.
    monkeypatch.setattr(
        middleware_mod, "get_authenticated_identity",
        lambda request: f"session:{fake_user['id']}",
    )

    # AUTH_REQUIRED must be true for the middleware to enforce — the
    # default in dev is false.
    monkeypatch.setenv("AUTH_REQUIRED", "true")


def test_plugin_read_route_allows_viewer(monkeypatch: pytest.MonkeyPatch):
    """A `read`-level route is granted to viewer+ by default."""
    slug = f"test-{uuid.uuid4().hex[:8]}"
    app = _build_test_app(slug, "read")
    _patch_get_me(monkeypatch, "viewer")
    client = TestClient(app)
    resp = client.get(f"/api/plugins/{slug}/data")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"ok": True, "slug": slug}


def test_plugin_admin_route_denies_viewer(monkeypatch: pytest.MonkeyPatch):
    """An `admin`-level route is granted to superadmin only by default —
    a viewer attempting to call it gets 403 with the permission name."""
    slug = f"test-{uuid.uuid4().hex[:8]}"
    app = _build_test_app(slug, "admin")
    _patch_get_me(monkeypatch, "viewer")
    client = TestClient(app)
    resp = client.get(f"/api/plugins/{slug}/data")
    assert resp.status_code == 403, resp.text
    body = resp.json()
    assert "Permission denied" in body["detail"]
    assert f"plugin.{slug}.admin" in body["detail"]


def test_plugin_admin_route_allows_superadmin(monkeypatch: pytest.MonkeyPatch):
    """Same admin-level route grants superadmin."""
    slug = f"test-{uuid.uuid4().hex[:8]}"
    app = _build_test_app(slug, "admin")
    _patch_get_me(monkeypatch, "superadmin")
    client = TestClient(app)
    resp = client.get(f"/api/plugins/{slug}/data")
    assert resp.status_code == 200, resp.text


def test_plugin_configure_route_denies_analyst(monkeypatch: pytest.MonkeyPatch):
    """`configure`-level is admin+ — analyst doesn't hold it."""
    slug = f"test-{uuid.uuid4().hex[:8]}"
    app = _build_test_app(slug, "configure")
    _patch_get_me(monkeypatch, "analyst")
    client = TestClient(app)
    resp = client.get(f"/api/plugins/{slug}/data")
    assert resp.status_code == 403


def test_plugin_write_route_allows_analyst(monkeypatch: pytest.MonkeyPatch):
    """`write`-level is analyst+."""
    slug = f"test-{uuid.uuid4().hex[:8]}"
    app = _build_test_app(slug, "write")
    _patch_get_me(monkeypatch, "analyst")
    client = TestClient(app)
    resp = client.get(f"/api/plugins/{slug}/data")
    assert resp.status_code == 200


# ── Through the real loader ─────────────────────────────────────────────
#
# Plugins are mounted with include_router(), which newer FastAPI versions
# keep as one entry in app.routes. These go through the loader's own
# registration so that a plugin's rules are enforced as in production.

ROLES = ["viewer", "analyst", "admin", "superadmin"]
DECLARED = {"permissions": {"default": "read", "routes": [
    {"method": "POST", "path": "*/notes/*", "level": "write"},
    {"method": "POST", "level": "configure"},
]}}


@pytest.fixture
def load_plugin(monkeypatch: pytest.MonkeyPatch):
    """load_plugin(manifest) mounts a plugin the way core does and returns
    call(method, path, role) for it."""
    from fastapi import APIRouter
    from apps.api.src import plugin_loader
    from apps.api.src.middleware import auth as middleware_mod
    from apps.api.src.rbac.routes import register_route

    def load(manifest: dict):
        slug = f"test-{uuid.uuid4().hex[:8]}"
        router = APIRouter()

        def add(method, path):
            router.add_api_route(f"/plugins/{slug}{path}", lambda: {"ran": path}, methods=[method])

        add("GET", "/data")
        add("POST", "/sync-now")
        add("POST", "/properties/{property_id}/select")
        add("POST", "/notes/{note_id}")
        add("POST", "/explicit")
        register_route("POST", f"/api/plugins/{slug}/explicit", "data.sync")

        core = APIRouter()
        core.add_api_route("/api/plugins/core-page", lambda: {"ran": "core"}, methods=["POST"])

        app = FastAPI()
        app.include_router(core)
        app.include_router(router, prefix="/api")
        monkeypatch.setattr(plugin_loader, "_load_plugin_manifests", lambda: {slug: manifest})
        plugin_loader._auto_register_plugin_routes(app)
        app.add_middleware(middleware_mod.AuthMiddleware)
        client = TestClient(app, headers={"X-Session-Token": "t"})

        def call(method, path, role):
            _patch_get_me(monkeypatch, role)
            full = path if path.startswith("/api/") else f"/api/plugins/{slug}{path}"
            return client.request(method, full)

        call.client, call.slug = client, slug
        return call

    return load


def _allowed(call, method, path) -> list[str]:
    result = {role: call(method, path, role).status_code for role in ROLES}
    assert set(result.values()) <= {200, 403}, result
    return [role for role, status in result.items() if status == 200]


@pytest.mark.parametrize("path, declared, default", [
    ("/sync-now", ["admin", "superadmin"], ["admin", "superadmin"]),
    ("/properties/123/select", ["admin", "superadmin"], ["admin", "superadmin"]),
    ("/properties/a%23b%3F/select", ["admin", "superadmin"], ["admin", "superadmin"]),
    ("/notes/5", ["analyst", "admin", "superadmin"], ["admin", "superadmin"]),
    # The plugin registered this one itself, as analyst+.
    ("/explicit", ["analyst", "admin", "superadmin"], ["analyst", "admin", "superadmin"]),
])
def test_mounted_plugin_actions_are_enforced(load_plugin, path, declared, default):
    assert _allowed(load_plugin(DECLARED), "POST", path) == declared
    assert _allowed(load_plugin({}), "POST", path) == default


@pytest.mark.parametrize("manifest", [DECLARED, {}])
def test_mounted_plugin_reads_stay_open_to_viewers(load_plugin, manifest):
    assert _allowed(load_plugin(manifest), "GET", "/data") == ROLES


def test_cores_own_routes_get_no_plugin_default(load_plugin):
    """A core route at a literal path under /api/plugins/ checks itself."""
    from apps.api.src.rbac import ROUTE_PERMISSIONS
    assert _allowed(load_plugin({}), "POST", "/api/plugins/core-page") == ROLES
    assert ("POST", "/api/plugins/core-page") not in ROUTE_PERMISSIONS


def test_api_keys_keep_instance_wide_access(load_plugin, monkeypatch):
    """docs/security-model.md: headless agents post to plugins with a key."""
    from apps.api.src.middleware import auth as middleware_mod
    call = load_plugin(DECLARED)
    _patch_get_me(monkeypatch, "viewer")
    monkeypatch.setattr(middleware_mod, "get_authenticated_identity", lambda r: "apikey:agent")
    assert call.client.post(f"/api/plugins/{call.slug}/sync-now").status_code == 200


@pytest.mark.parametrize("role, status", [("viewer", 403), ("admin", 200), (None, 403)])
def test_admin_proxy_cookie_uses_the_users_role(load_plugin, monkeypatch, role, status):
    """B304 cookie requests carry no session token. None = user not found."""
    import contextlib
    from types import SimpleNamespace
    from fastapi import HTTPException
    import apps.api.src.db as db_mod
    import apps.api.src.routes.auth as auth_mod

    def no_session(*_a, **_k):
        raise HTTPException(401, "Not authenticated")

    call = load_plugin(DECLARED)
    _patch_get_me(monkeypatch, "viewer")
    monkeypatch.setattr(auth_mod, "get_me", no_session)
    asked = []
    cursor = SimpleNamespace(execute=lambda sql, params: asked.append(params),
                             fetchone=lambda: (role,) if role else None)
    monkeypatch.setattr(db_mod, "get_pg_conn",
                        lambda: contextlib.nullcontext(SimpleNamespace(cursor=lambda: cursor)))
    client = TestClient(call.client.app)
    assert client.post(f"/api/plugins/{call.slug}/sync-now").status_code == status
    assert ("test-user",) in asked


def test_the_route_that_runs_is_the_one_checked(monkeypatch):
    """`/items/{id}` is tried before `/items/bulk`, so its rule applies."""
    from fastapi import APIRouter
    from apps.api.src import plugin_loader
    from apps.api.src.rbac import match_plugin_route_permission

    slug = f"test-{uuid.uuid4().hex[:8]}"
    base = f"/api/plugins/{slug}"
    router = APIRouter()
    for path in ("/items/{id}", "/items/bulk"):
        router.add_api_route(base + path, lambda: {}, methods=["POST"])
    app = FastAPI()
    app.include_router(router)
    monkeypatch.setattr(plugin_loader, "_load_plugin_manifests", lambda: {slug: {"permissions": {
        "default": "admin", "routes": [{"path": f"{base}/items/bulk", "level": "read"}]}}})
    plugin_loader._auto_register_plugin_routes(app)
    assert match_plugin_route_permission("POST", f"{base}/items/bulk") == f"plugin.{slug}.admin"


def test_unreadable_manifest_still_gets_the_defaults(monkeypatch, tmp_path):
    from apps.api.src import plugin_loader
    (tmp_path / "plugin.yaml").write_text("permissions: [unclosed")
    monkeypatch.setattr(plugin_loader, "discover_plugins", lambda: [{"slug": "broken", "dir": tmp_path}])
    assert plugin_loader._load_plugin_manifests() == {"broken": {}}
