"""B358: AI access — policy, OAuth, tokens, MCP. No database: lookups are
replaced. The end-to-end flow against a live API is exercised by hand
(register → consent → PKCE token → MCP → refresh rotation → revoke).
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.ai import oauth, policy, tokens  # noqa: E402
from apps.api.src.ai.oauth import OAuthError, RedirectableError  # noqa: E402
from apps.api.src.mcp import server  # noqa: E402
from apps.api.src.rbac import permissions as perms  # noqa: E402
from apps.api.src.rbac import plugin_visibility as pv  # noqa: E402


# ── Permissions ──────────────────────────────────────────────────────────

def test_ai_permissions_belong_to_superadmin_and_manage_is_sensitive():
    assert "mcp.use" in perms.PERMISSIONS and "mcp.manage" in perms.PERMISSIONS
    for role in ("viewer", "analyst", "admin"):
        assert "mcp.use" not in perms.ROLE_PERMISSIONS[role]
        assert "mcp.manage" not in perms.ROLE_PERMISSIONS[role]
    assert {"mcp.use", "mcp.manage"} <= perms.ROLE_PERMISSIONS["superadmin"]
    assert perms.is_sensitive_permission("mcp.manage")
    assert not perms.is_sensitive_permission("mcp.use")   # a superadmin may give it to any role


# ── The `ai:` block in plugin.yaml ───────────────────────────────────────

@pytest.mark.parametrize("block,allowed,error", [
    (None, False, None),                                     # not mentioned: not allowed
    ({}, False, None),
    ({"allowed": False}, False, None),
    ({"allowed": True}, True, None),
    ({"exclude_tables": ["t1"]}, False, None),               # lists alone allow nothing
    ({"allowed": True, "exclude_tables": ["t1"], "exclude_columns": {"t2": ["email"]}}, True, None),
    ("yes", False, "mapping"),
    ({"allowed": "no"}, False, "true or false"),
    ({"exclude_tables": "t1"}, False, "list"),
    ({"exclude_columns": {"t": "email"}}, False, "map"),
    ({"alowed": True}, False, "unknown"),
])
def test_ai_block_parsing_fails_closed(block, allowed, error):
    pol = policy.parse_ai_block(block)
    assert pol.allowed is allowed
    assert (pol.error is None) if error is None else (error in pol.error)


# ── A plugin nobody has seen before ──────────────────────────────────────

@pytest.fixture
def plugin_dirs(tmp_path, monkeypatch):
    """A fresh plugins/installed with plugins written by the test."""
    from apps.api.src.routes import plugins as plugins_routes
    monkeypatch.setattr(plugins_routes, "ACTIVE_PLUGIN_DIRS", [tmp_path])
    policy._MANIFEST_CACHE.clear()

    def add(slug: str, body: str):
        d = tmp_path / slug
        d.mkdir()
        (d / "plugin.yaml").write_text(body)
    return add


def _user(role="analyst", uid="u1", **ai):
    return {"id": uid, "role": role, "is_active": True, "ai_access": False, "ai_plugins": [], "ai_connections": [], **ai}


def test_future_plugin_stays_away_from_ai_until_picked_and_needs_no_code(plugin_dirs, monkeypatch):
    plugin_dirs("acme-crm", "name: acme-crm\ndisplay_name: Acme CRM\nai:\n  allowed: true\n"
                "databases:\n  postgres:\n    tables: [acme_deals]\n")
    plugin_dirs("acme-silent", "name: acme-silent\n")
    plugin_dirs("acme-pii", "name: acme-pii\nai:\n  allowed: false\n")
    plugin_dirs("acme-db", "name: acme-db\ntype: utility\nai:\n  allowed: true\n")
    plugin_dirs("acme-bad", "name: acme-bad\nai: true\n")
    monkeypatch.setattr(pv, "is_per_user_filter_enabled", lambda: False)

    assert policy.offerable_plugins() == {"acme-crm"}            # utility, silent, forbidden and malformed never are
    assert policy.ai_plugins_for_user(_user()) == set()           # installed, but nobody picked it
    picked = _user(ai_plugins=["acme-crm", "acme-pii", "acme-bad", "acme-silent"])
    assert policy.ai_plugins_for_user(picked) == {"acme-crm"}     # what the author didn't allow wins over a pick
    everything = _user(ai_plugins=None)                           # "all, including new ones"
    assert policy.ai_plugins_for_user(everything) == {"acme-crm"}
    plugin_dirs("acme-new", "name: acme-new\nai:\n  allowed: true\n")                  # installed later
    assert "acme-new" in policy.ai_plugins_for_user(everything)
    assert "acme-new" not in policy.ai_plugins_for_user(picked)
    assert policy.plugin_ai_policy("acme-bad").error


def test_ai_plugins_never_exceed_the_persons_own_plugin_access(plugin_dirs, monkeypatch):
    plugin_dirs("p1", "name: p1\nai:\n  allowed: true\n")
    plugin_dirs("p2", "name: p2\nai:\n  allowed: true\n")
    monkeypatch.setattr(pv, "is_per_user_filter_enabled", lambda: True)
    monkeypatch.setattr(pv, "allowed_plugin_slugs_for_user", lambda uid, role: {"p2"})
    assert policy.plugins_user_can_use(_user()) == {"p2"}
    assert policy.ai_plugins_for_user(_user(ai_plugins=None)) == {"p2"}
    assert policy.ai_plugins_for_user(_user(ai_plugins=["p1"])) == set()


def test_a_malformed_pick_counts_as_nothing():
    assert policy._picked("p1") == set()
    assert policy._picked(None) is None
    assert policy._picked(["a", "b"]) == {"a", "b"}


def test_ai_connections_are_picked_from_those_the_person_may_query(monkeypatch):
    conns = [{"id": "c1", "name": "CH", "engine": "clickhouse"}, {"id": "c2", "name": "My", "engine": "mysql"}]
    monkeypatch.setattr(policy, "queryable_connections", lambda user: conns)
    assert policy.ai_connections_for_user(_user()) == []
    assert policy.ai_connections_for_user(_user(ai_connections=["c2", "c9"])) == [conns[1]]
    assert policy.ai_connections_for_user(_user(ai_connections=None)) == conns


def test_manifest_cache_rereads_a_changed_plugin_yaml(plugin_dirs):
    plugin_dirs("p3", "name: p3\nai:\n  allowed: true\n")
    assert policy.plugin_ai_policy("p3").allowed
    import os
    import time
    path = next(iter(policy._MANIFEST_CACHE))  # noqa: F841 — cached now
    from apps.api.src.routes import plugins as plugins_routes
    f = plugins_routes.ACTIVE_PLUGIN_DIRS[0] / "p3" / "plugin.yaml"
    f.write_text("name: p3\nai:\n  allowed: false\n")
    os.utime(f, (time.time() + 5, time.time() + 5))
    assert not policy.plugin_ai_policy("p3").allowed


def test_slugs_are_checked_before_touching_the_filesystem():
    assert policy.installed_manifest("../etc") is None
    assert policy.installed_manifest("A B") is None


# ── Who has AI access ────────────────────────────────────────────────────

def test_ai_access_by_role_or_turned_on_for_the_person(monkeypatch):
    monkeypatch.setattr(policy, "mcp_enabled", lambda: True)
    assert policy.has_ai_access(_user("superadmin"))
    assert not policy.has_ai_access(_user("analyst"))
    assert policy.has_ai_access(_user("analyst", ai_access=True))
    assert not policy.has_ai_access(_user("analyst", ai_access="yes"))   # only a real true counts
    assert not policy.has_ai_access({**_user("superadmin"), "is_active": False})
    monkeypatch.setattr(policy, "mcp_enabled", lambda: False)
    assert not policy.has_ai_access(_user("superadmin"))


def test_mcp_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_MCP", "off")
    assert not policy.mcp_enabled()
    monkeypatch.setenv("NOUSVIZ_MCP", "on")
    assert policy.mcp_enabled()


# ── Tokens: scopes never exceed the role ─────────────────────────────────

def _principal(role="analyst", plugins=None, scopes=("read",)):
    return tokens.AiPrincipal(user=_user(role, ai_plugins=plugins), grant_id="g", grant_kind="oauth", client_id="c",
                              client_name="App", scopes=frozenset(scopes))


def test_principal_permissions_are_role_and_scope():
    p = _principal("analyst")
    assert p.allows("dashboards.read")
    assert not p.allows("dashboards.write")     # analyst may, the read scope doesn't
    assert not _principal("superadmin").allows("plugins.install")
    assert not _principal("viewer", scopes=()).allows("dashboards.read")


def test_ai_data_access_is_never_admin_and_has_no_utility_pass():
    access = pv.DataAccess("u1", "superadmin", frozenset({"p1"}), ai=_principal("superadmin"))
    assert not access.is_admin
    assert access.can_access_plugin("p1") and not access.can_access_plugin("webhooks")
    assert access.can_access_plugin("core") and access.can_access_plugin(None)
    assert not access.has_permission("plugins.install")


def test_data_access_uses_the_ai_principal(monkeypatch):
    monkeypatch.setattr(policy, "ai_plugins_for_user", lambda user: {"p1", "p2"} & set(user["ai_plugins"] or {"p1", "p2"}))
    req = SimpleNamespace(state=SimpleNamespace(ai_principal=_principal(plugins=["p2"])), headers={})
    access = pv.data_access(req)
    assert access.ai is not None and access.allowed_plugins == frozenset({"p2"})


def test_tokens_have_recognisable_prefixes_and_only_hashes_are_stored():
    assert tokens.new_token("access").startswith("nva_")
    assert tokens.new_token("refresh").startswith("nvr_")
    assert tokens.looks_like_ai_token("nva_x") and tokens.looks_like_ai_token("nv_apikey")
    assert not tokens.looks_like_ai_token("nvr_x")            # refresh tokens only go to /token
    assert tokens.REFRESH_TTL is None                          # connected until disconnected
    assert tokens.hash_token("abc") == hashlib.sha256(b"abc").hexdigest()
    assert tokens.normalise_scopes(["read", "admin", "write"]) == ["read"]
    assert tokens.normalise_scopes(None) == ["dashboards", "read"]   # dashboards by default


# ── OAuth: redirects, PKCE, clients ──────────────────────────────────────

@pytest.mark.parametrize("uri,ok", [
    ("https://claude.ai/api/mcp/auth_callback", True),
    ("http://localhost:33418/callback", True),
    ("http://127.0.0.1:5000/cb", True),
    ("cursor://anysphere.cursor-mcp/oauth/callback", True),
    ("http://evil.example/cb", False),
    ("javascript:alert(1)", False),
    ("data:text/html,x", False),
    ("file:///etc/passwd", False),
    ("https://x.example/cb#frag", False),
])
def test_redirect_uris(uri, ok):
    assert oauth.valid_redirect_uri(uri) is ok


def test_loopback_redirects_may_change_port_but_nothing_else():
    reg = ["http://localhost:33418/callback"]
    assert oauth.redirect_uri_matches("http://localhost:51234/callback", reg)
    assert not oauth.redirect_uri_matches("http://localhost:51234/other", reg)
    assert not oauth.redirect_uri_matches("http://127.0.0.1:33418/callback", reg)
    assert not oauth.redirect_uri_matches("https://claude.ai/api/mcp/auth_callback", reg)
    assert oauth.redirect_uri_matches("https://claude.ai/cb", ["https://claude.ai/cb"])
    assert not oauth.redirect_uri_matches("https://claude.ai/cb2", ["https://claude.ai/cb"])


def test_pkce_s256():
    verifier = "v" * 64
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert oauth.pkce_matches(verifier, challenge)
    assert not oauth.pkce_matches("w" * 64, challenge)
    assert not oauth.pkce_matches("short", challenge)


class _Cur:
    """Just enough cursor for resolve_client / register_client."""

    def __init__(self, rows=None):
        self.rows = rows or {}
        self.last = None
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        self.last = self.rows.get(params[0]) if params and "FROM ai_oauth_clients WHERE client_id" in sql else None
        if sql.lstrip().startswith("INSERT INTO ai_oauth_clients") and params:
            cid = params[0]
            uris = params[2] if "'cimd'" in sql else params[2]
            self.rows[cid] = (cid, "cimd" if "'cimd'" in sql else "dcr", params[1], uris, {}, None)

    def fetchone(self):
        return self.last


def test_register_client_validates_and_returns_a_public_client():
    cur = _Cur()
    out = oauth.register_client(cur, {"client_name": "Claude Code", "redirect_uris": ["http://localhost:1/cb"]})
    assert out["client_id"].startswith("dcr_") and out["token_endpoint_auth_method"] == "none"
    with pytest.raises(OAuthError):
        oauth.register_client(cur, {"redirect_uris": []})
    with pytest.raises(OAuthError):
        oauth.register_client(cur, {"redirect_uris": ["http://localhost/cb"], "token_endpoint_auth_method": "client_secret_basic"})


class _Res:
    def __init__(self, body: bytes):
        self.body = body

    def read(self, n=-1):
        return self.body[:n] if n >= 0 else self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener(doc):
    raw = doc if isinstance(doc, bytes) else json.dumps(doc).encode()
    return lambda req, timeout=None: _Res(raw)


CIMD = "https://app.example.com/oauth/client.json"


def test_client_metadata_documents_are_checked():
    good = {"client_id": CIMD, "client_name": "Example", "redirect_uris": ["https://app.example.com/cb"]}
    assert oauth.fetch_client_metadata(CIMD, opener=_opener(good))["client_name"] == "Example"
    for bad in ({**good, "client_id": "https://other.example/x"},
                {**good, "redirect_uris": ["javascript:x"]},
                {**good, "token_endpoint_auth_method": "private_key_jwt"}):
        with pytest.raises(OAuthError):
            oauth.fetch_client_metadata(CIMD, opener=_opener(bad))
    with pytest.raises(OAuthError):
        oauth.fetch_client_metadata(CIMD, opener=_opener(b"x" * (oauth.CIMD_MAX_BYTES + 10)))
    with pytest.raises(OAuthError):
        oauth.fetch_client_metadata("http://app.example.com/c.json", opener=_opener(good))


def test_client_metadata_url_must_resolve_to_a_public_address(monkeypatch):
    monkeypatch.setattr(oauth.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))])
    with pytest.raises(OAuthError, match="public address"):
        oauth.fetch_client_metadata(CIMD)


def _auth_request(**over):
    challenge = base64.urlsafe_b64encode(hashlib.sha256(b"v" * 64).digest()).rstrip(b"=").decode()
    q = {"response_type": "code", "client_id": "dcr_1", "redirect_uri": "http://localhost:9/cb",
         "code_challenge": challenge, "code_challenge_method": "S256", "state": "s1"}
    q.update(over)
    return q


def test_authorization_request_checks(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://nv.example.com")
    rows = {"dcr_1": ("dcr_1", "dcr", "App", ["http://localhost:1/cb"], {}, None)}
    req = oauth.check_authorization_request(_Cur(dict(rows)), _auth_request())
    assert req["scopes"] == ["dashboards", "read"] and req["resource"] == "https://nv.example.com/mcp"
    # Bad client or redirect: an error for the user, never a redirect.
    for q in (_auth_request(client_id="nope"), _auth_request(redirect_uri="https://evil.example/cb")):
        with pytest.raises(OAuthError) as e:
            oauth.check_authorization_request(_Cur(dict(rows)), q)
        assert not isinstance(e.value, RedirectableError)
    # Everything else goes back to the app as an error.
    for q in (_auth_request(response_type="token"), _auth_request(code_challenge_method="plain"),
              _auth_request(resource="https://nv.example.com/api/mcp")):
        with pytest.raises(RedirectableError):
            oauth.check_authorization_request(_Cur(dict(rows)), q)


def test_metadata_documents(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://nv.example.com/")
    prm = oauth.protected_resource_metadata()
    assert prm["resource"] == "https://nv.example.com/mcp"
    assert prm["authorization_servers"] == ["https://nv.example.com"]
    asm = oauth.authorization_server_metadata()
    assert asm["issuer"] == "https://nv.example.com"
    assert asm["code_challenge_methods_supported"] == ["S256"]
    assert asm["client_id_metadata_document_supported"] is True
    assert asm["authorization_endpoint"] == "https://nv.example.com/oauth/authorize"


# ── Reachability for the Connect page ────────────────────────────────────

@pytest.mark.parametrize("base,kind,cloud,signin", [
    ("https://nousviz.example.com", "public", True, True),
    ("http://nousviz.example.com", "public", False, False),
    ("http://192.168.1.20:8080", "private", False, False),
    ("https://192.168.1.20", "private", False, True),
    ("http://localhost:5173", "localhost", False, True),
    ("http://nuc.local", "private", False, False),
])
def test_reachability(base, kind, cloud, signin):
    from apps.api.src.routes.ai import reachability
    r = reachability(base)
    assert (r.host_kind, r.cloud_apps, r.oauth) == (kind, cloud, signin)


# ── MCP messages ─────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _no_activity_log(monkeypatch):
    """Tool calls write an Activity entry (B359); not from unit tests."""
    monkeypatch.setattr(server, "_audit", lambda *a, **k: None)


def _req():
    return SimpleNamespace(state=SimpleNamespace(ai_principal=_principal()), headers={})


def test_initialize_negotiates_the_protocol_version():
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                         "params": {"protocolVersion": "2025-06-18"}})
    assert out["result"]["protocolVersion"] == "2025-06-18"
    assert out["result"]["capabilities"] == {"tools": {"listChanged": False}, "resources": {"listChanged": False}}
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                         "params": {"protocolVersion": "1999-01-01"}})
    assert out["result"]["protocolVersion"] == server.LATEST_VERSION


def test_notifications_get_no_reply_and_unknown_methods_an_error():
    assert server.handle_message(_req(), {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle_message(_req(), {"jsonrpc": "2.0", "id": 2, "method": "nope"})["error"]["code"] == -32601
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}})
    assert out["error"]["code"] == -32602


def test_tools_are_read_only_and_described():
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 4, "method": "tools/list"})
    writes = {"nousviz_create_dashboard", "nousviz_update_dashboard", "nousviz_delete_dashboard"}  # the only writes
    for tool in out["result"]["tools"]:
        assert tool["annotations"]["readOnlyHint"] is (tool["name"] not in writes)
        if tool["name"] in ("nousviz_update_dashboard", "nousviz_delete_dashboard"):
            assert tool["annotations"]["destructiveHint"] is True
        assert tool["inputSchema"]["type"] == "object" and tool["description"]


def test_a_failing_tool_is_a_tool_error_not_a_protocol_error(monkeypatch):
    from apps.api.src.mcp import tools as tools_mod
    boom = tools_mod.Tool(name="boom", title="b", description="d", input_schema={"type": "object"},
                          handler=lambda r, a: 1 / 0)
    monkeypatch.setitem(server.TOOLS, "boom", boom)
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "boom"}})
    assert out["result"]["isError"] is True


def test_tool_results_are_compact_json_matching_the_structured_result(monkeypatch):
    import json
    from apps.api.src.mcp import tools as tools_mod
    data = {"plugins": [{"id": "a", "name": "Ä"}], "n": 1}
    echo = tools_mod.Tool(name="echo", title="e", description="d", input_schema={"type": "object"},
                          handler=lambda r, a: data)
    monkeypatch.setitem(server.TOOLS, "echo", echo)
    out = server.handle_message(_req(), {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "echo"}})
    text = out["result"]["content"][0]["text"]
    assert text == '{"plugins":[{"id":"a","name":"Ä"}],"n":1}'  # no spaces, no newlines
    assert json.loads(text) == out["result"]["structuredContent"] == data


def test_unauthorized_points_clients_at_the_sign_in_metadata(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://nv.example.com")
    res = server._unauthorized()
    assert res.status_code == 401
    assert 'resource_metadata="https://nv.example.com/.well-known/oauth-protected-resource/mcp"' in res.headers["www-authenticate"]


def test_origin_check(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://nv.example.com")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    assert server._origin_allowed(None)
    assert server._origin_allowed("https://nv.example.com")
    assert server._origin_allowed("http://localhost:5173")
    assert not server._origin_allowed("https://evil.example")


def test_get_me_returns_the_ai_principals_user_and_caches_sessions(monkeypatch):
    from apps.api.src.routes import auth
    req = SimpleNamespace(state=SimpleNamespace(ai_principal=_principal()), headers={})
    assert auth.get_me(req)["id"] == "u1"
    # Session lookups: one database round-trip per request.
    calls = []

    class _C:
        def execute(self, *a):
            calls.append(a)

        def fetchone(self):
            return {"id": "u2", "role": "viewer", "email": "v@x"}

    class _Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(auth, "get_pg_conn", lambda: _Conn())
    monkeypatch.setattr(auth, "dict_cursor", lambda conn: _C())
    req = SimpleNamespace(state=SimpleNamespace(), headers={"X-Session-Token": "t"})
    assert auth.get_me(req)["id"] == "u2" and auth.get_me(req)["id"] == "u2"
    assert len(calls) == 1


# ── /api/query on external connections ───────────────────────────────────

def test_external_query_needs_a_connection_grant(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from apps.api.src.routes import query

    class _C:
        def execute(self, *a):
            pass

        def fetchone(self):
            return ({"host": "h"}, "conn-1")

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(query, "get_pg_conn", lambda: _C())
    monkeypatch.setattr(policy, "can_query_connection", lambda user, cid: bool(user) and user.get("role") == "admin")
    with pytest.raises(HTTPException) as e:
        asyncio.run(query._query_external("mysql", "SELECT 1", 10, user={"id": "u", "role": "analyst"}))
    assert e.value.status_code == 403


# ── API keys from Settings → Security ────────────────────────────────────

def test_personal_api_keys_never_pass_as_x_api_key():
    import inspect
    from apps.api.src.middleware import auth as mw
    assert "k.user_id IS NULL" in inspect.getsource(mw._verify_api_key)


class _KeyCur:
    def __init__(self, row):
        self.row, self.sql = row, []

    def execute(self, sql, params=None):
        self.sql.append(sql)

    def fetchone(self):
        return self.row


class _KeyConn:
    def __init__(self, cur):
        self.cur = cur

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _key_row(**over):
    row = {"key_id": "k1", "key_name": "Cursor on my laptop", "user_id": "u1", "email": "a@x", "name": "A",
           "role": "analyst", "is_active": True, "ai_access": True, "ai_plugins": ["p1"], "ai_connections": []}
    row.update(over)
    return row


def test_a_personal_api_key_acts_as_its_owner(monkeypatch):
    from apps.api.src import db
    cur = _KeyCur(_key_row())
    monkeypatch.setattr(db, "get_pg_conn", lambda: _KeyConn(cur))
    monkeypatch.setattr(db, "dict_cursor", lambda conn: conn.cur)
    monkeypatch.setattr(policy, "mcp_enabled", lambda: True)
    p = tokens.verify_bearer("nv_" + "x" * 40)
    assert p is not None and p.grant_kind == "key" and p.client_name == "Cursor on my laptop"
    assert p.user["id"] == "u1" and p.scopes == frozenset({"read", "dashboards"}) and p.user["ai_plugins"] == ["p1"]
    assert "FROM api_keys k JOIN users u ON u.id = k.user_id" in cur.sql[0]   # owner-less keys can't match


def test_an_api_key_stops_when_its_owner_loses_ai_access(monkeypatch):
    from apps.api.src import db
    cur = _KeyCur(_key_row(ai_access=False))
    monkeypatch.setattr(db, "get_pg_conn", lambda: _KeyConn(cur))
    monkeypatch.setattr(db, "dict_cursor", lambda conn: conn.cur)
    monkeypatch.setattr(policy, "mcp_enabled", lambda: True)
    assert tokens.verify_bearer("nv_" + "y" * 40) is None
