"""AI integration routes (B358).

* /api/ai/connect, /apps              — Settings → AI integrations
* /api/ai/users/{id}                  — a person's AI access (System → Users,
                                        mcp.manage)
* /api/ai/oauth/authorize             — the consent screen (signed-in user)
* /api/ai/oauth/token|register|revoke — OAuth protocol endpoints (public;
                                        the request itself is the credential)
* /.well-known/oauth-*                — discovery documents (wellknown_router)

API keys for AI apps that can't sign in are the personal keys in
Settings → Security (routes/settings.py).
"""
from __future__ import annotations

import ipaddress
import json
import logging
import urllib.parse
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from ..ai import limits, oauth, policy, tokens
from ..ai.oauth import OAuthError, RedirectableError
from ..db import dict_cursor, get_pg_conn
from ..models._errors import ErrorDetail, RBACErrorDetail
from ..models.ai import (
    AiApp, AiAppsResponse, AiChartResponse, AiChoice, AiConnectResponse, AiConnectionRef, AiConsentRequest,
    AiConsentResponse, AiConsentResult, AiPick, AiPluginRef, AiReachability, AiRevokeResponse,
    AiUserSettings, AiUserSettingsRequest,
)
from ..rbac import register_route, requires
from .auth import get_me

logger = logging.getLogger("nousviz.ai.routes")

router = APIRouter(prefix="/ai", tags=["ai"])
wellknown_router = APIRouter(include_in_schema=False)

register_route("GET", "/api/ai/connect", "users.read_self")
register_route("GET", "/api/ai/apps", "users.read_self")
register_route("DELETE", "/api/ai/apps/{grant_id}", "users.read_self")
register_route("GET", "/api/ai/oauth/authorize", "users.read_self")
register_route("POST", "/api/ai/oauth/authorize", "users.read_self")
register_route("GET", "/api/ai/users/{user_id}", "mcp.manage")
register_route("PUT", "/api/ai/users/{user_id}", "mcp.manage")
register_route("GET", "/api/ai/charts/{chart_id}", "users.read_self")

_AUTH_ERRORS = {
    401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
    403: {"model": RBACErrorDetail, "description": "Caller lacks the required permission or AI access."},
}


# ── Helpers ──────────────────────────────────────────────────────────────

def reachability(base: str) -> AiReachability:
    """Can AI apps reach this server? claude.ai and ChatGPT connect from
    their own clouds, so they need a public https address; coding tools on
    the user's machine (Claude Code, Cursor, VS Code) only need to reach it."""
    parts = urllib.parse.urlsplit(base)
    host = (parts.hostname or "").lower()
    https = parts.scheme == "https"
    if host in ("localhost", "127.0.0.1", "::1"):
        kind = "localhost"
    else:
        try:
            ip = ipaddress.ip_address(host)
            kind = "public" if ip.is_global else "private"
        except ValueError:
            kind = "private" if ("." not in host or host.endswith((".local", ".lan", ".internal", ".home"))) else "public"
    return AiReachability(https=https, host_kind=kind, cloud_apps=https and kind == "public",
                          oauth=https or kind == "localhost")


def _plugin_refs(slugs) -> list[AiPluginRef]:
    out = []
    for slug in sorted(slugs or ()):
        manifest = policy.installed_manifest(slug) or {}
        out.append(AiPluginRef(id=slug, name=manifest.get("display_name") or slug))
    return out


def _iso(v) -> Optional[str]:
    return v.isoformat() if v is not None else None


def _apps(cur, user_id: str) -> list[AiApp]:
    cur.execute(
        """
        SELECT g.id::text AS id, g.name, c.kind AS client_kind, c.client_id, g.scopes, g.created_at, g.last_used_at
        FROM ai_oauth_grants g JOIN ai_oauth_clients c ON c.client_id = g.client_id
        WHERE g.revoked_at IS NULL AND g.user_id = %s::uuid
        ORDER BY g.last_used_at DESC NULLS LAST, g.created_at DESC
        """,
        (user_id,),
    )
    return [
        AiApp(id=r["id"], name=r["name"], client_kind=r["client_kind"],
              verified_host=urllib.parse.urlsplit(r["client_id"]).hostname if r["client_kind"] == "cimd" else None,
              scopes=list(r["scopes"] or []), created_at=_iso(r["created_at"]), last_used_at=_iso(r["last_used_at"]))
        for r in cur.fetchall()
    ]


def _key_count(cur, user_id: str) -> int:
    cur.execute("SELECT count(*) AS n FROM api_keys WHERE user_id = %s::uuid AND revoked_at IS NULL", (user_id,))
    row = cur.fetchone()
    return int(row["n"] if isinstance(row, dict) else row[0])


def _require_ai_access(user: dict) -> None:
    if not policy.has_ai_access(user):
        raise HTTPException(403, "You don't have AI access. A superadmin can turn it on for you in System → Users.")


def _can_manage(user: dict) -> bool:
    from ..rbac.permissions import role_has_permission
    return role_has_permission(user.get("role") or "", "mcp.manage")


_LOG_MESSAGES = {
    "ai_app_connect": lambda d: f"AI app connected: {d.get('client')}",
    "ai_app_revoke": lambda d: f"AI app disconnected: {d.get('name')}",
    "ai_access_set": lambda d: f"AI access {'on' if d.get('ai_access') else 'off'} for {d.get('email')}",
}


def _record(action: str, detail: dict, actor: Optional[str] = None) -> None:
    """Activity, and System → Logs (source "ai") where admins read it."""
    try:
        from .activity import record_activity
        record_activity(action=action, detail=detail, user_id=actor)
        from ..log_events import log_job_event
        message = _LOG_MESSAGES.get(action, lambda d: action)(detail)
        log_job_event("info", message, {"action": action, **detail}, source="ai", actor_user_id=actor)
    except Exception:  # noqa: BLE001 — the audit trail is best-effort here
        logger.warning("ai: activity record failed", exc_info=True)


# ── Charts AI apps showed (links from nousviz_show_chart) ───────────────

@router.get("/charts/{chart_id}", operation_id="ai.charts.get", response_model=AiChartResponse,
            response_model_exclude_none=True,
            summary="A chart an AI app showed you, to open in NousViz",
            responses={**_AUTH_ERRORS, 404: {"model": ErrorDetail, "description": "No such chart."}})
def get_chart(chart_id: str, request: Request, _: None = Depends(requires("users.read_self"))):
    """What to draw for a chart link. Only the person the chart was made
    for may open it; anyone else gets 404, as for a chart that doesn't
    exist. The page runs the SQL through /api/query as the viewer."""
    user = get_me(request)
    if len(chart_id) > 64:
        raise HTTPException(404, "No such chart.")
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT spec, client_name, created_at FROM ai_charts WHERE id = %s AND user_id = %s::uuid",
                    (chart_id, str(user["id"])))
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "No such chart. Chart links open only for the person they were made for, "
                                 "for 90 days.")
    spec = row[0] if isinstance(row[0], dict) else json.loads(row[0] or "{}")
    return AiChartResponse(id=chart_id, title=spec.get("title") or "Chart", type=spec.get("type") or "table",
                           sql=spec.get("sql") or "", connection_id=spec.get("connection_id"),
                           db_engine=spec.get("db_engine"), x=spec.get("x"), y=spec.get("y"),
                           format=spec.get("format"), client_name=row[1], created_at=_iso(row[2]))


# ── Settings → AI integrations ───────────────────────────────────────────

@router.get("/connect", operation_id="ai.connect.get", response_model=AiConnectResponse,
            summary="What Settings → AI integrations needs: MCP URL, reachability, what AI may see",
            responses=_AUTH_ERRORS)
def get_connect(request: Request, _: None = Depends(requires("users.read_self"))):
    """The MCP server URL, whether AI apps can reach it, and what an AI app
    connected by this user would see."""
    user = get_me(request)
    has = policy.has_ai_access(user)
    from .health import APP_VERSION
    with get_pg_conn() as conn:
        keys = _key_count(dict_cursor(conn), str(user["id"]))
    return AiConnectResponse(
        mcp_url=oauth.mcp_url(), base_url=oauth.base_url(), reachability=reachability(oauth.base_url()),
        mcp_enabled=policy.mcp_enabled(), ai_access=has, can_manage=_can_manage(user),
        plugins=_plugin_refs(policy.ai_plugins_for_user(user)) if has else [],
        connections=[AiConnectionRef(**c) for c in policy.ai_connections_for_user(user)] if has else [],
        api_keys=keys, server_version=str(APP_VERSION),
    )


@router.get("/apps", operation_id="ai.apps.list", response_model=AiAppsResponse,
            summary="My connected AI apps", responses=_AUTH_ERRORS)
def list_my_apps(request: Request, _: None = Depends(requires("users.read_self"))):
    """AI apps signed in to the current user's account."""
    user = get_me(request)
    with get_pg_conn() as conn:
        return AiAppsResponse(apps=_apps(dict_cursor(conn), str(user["id"])))


@router.delete("/apps/{grant_id}", operation_id="ai.apps.revoke", response_model=AiRevokeResponse,
               summary="Disconnect an AI app",
               responses={**_AUTH_ERRORS, 404: {"model": ErrorDetail, "description": "No such app."}})
def revoke_app(grant_id: str, request: Request, _: None = Depends(requires("users.read_self"))):
    """Disconnect one of the user's AI apps (any user's, with mcp.manage).
    Its tokens stop working immediately."""
    user = get_me(request)
    if not tokens.is_uuid(grant_id):
        raise HTTPException(404, "No such app.")
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id::text, name FROM ai_oauth_grants WHERE id = %s::uuid AND revoked_at IS NULL",
                    (grant_id,))
        row = cur.fetchone()
        if not row or (row[0] != str(user["id"]) and not _can_manage(user)):
            raise HTTPException(404, "No such app.")
        tokens.revoke_grant(cur, grant_id, str(user["id"]))
    _record("ai_app_revoke", {"grant_id": grant_id, "name": row[1], "owner": row[0]}, actor=str(user["id"]))
    return AiRevokeResponse(revoked=True)


# ── Consent screen ───────────────────────────────────────────────────────

def _oauth_error_response(e: OAuthError):
    detail = {"error": e.error, "error_description": e.description}
    if isinstance(e, RedirectableError):
        detail["redirect_to"] = oauth.redirect_with(e.request["redirect_uri"], {
            "error": e.error, "error_description": e.description, "state": e.request.get("state"),
            "iss": oauth.base_url()})
    raise HTTPException(400, detail)


@router.get("/oauth/authorize", operation_id="ai.oauth.authorize_check", response_model=AiConsentResponse,
            summary="Check an AI app's sign-in request for the consent screen",
            responses={**_AUTH_ERRORS, 400: {"model": ErrorDetail, "description": "Invalid request."}})
def authorize_check(request: Request, _: None = Depends(requires("users.read_self"))):
    """Validates the OAuth request the app sent (query string as received)
    and says what the consent screen should show."""
    user = get_me(request)
    q = dict(request.query_params)
    try:
        with get_pg_conn() as conn:
            req = oauth.check_authorization_request(conn.cursor(), q)
    except OAuthError as e:
        _oauth_error_response(e)
    has = policy.has_ai_access(user)
    summary = oauth.client_summary(req["client"])
    return AiConsentResponse(
        client=summary, redirect_host=urllib.parse.urlsplit(req["redirect_uri"]).netloc or req["redirect_uri"],
        scopes=req["scopes"], user={"name": user.get("name"), "email": user.get("email"), "role": user.get("role")},
        ai_access=has,
        plugins=_plugin_refs(policy.ai_plugins_for_user(user)) if has else [],
        connections=[AiConnectionRef(**c) for c in policy.ai_connections_for_user(user)] if has else [],
        dashboards=has and "dashboards" in req["scopes"] and _role_may(user, "dashboards.write"),
    )


def _role_may(user: dict, permission: str) -> bool:
    from ..rbac.permissions import role_has_permission
    return role_has_permission(user.get("role") or "", permission)


@router.post("/oauth/authorize", operation_id="ai.oauth.authorize_decide", response_model=AiConsentResult,
             summary="Allow or deny an AI app's sign-in request",
             responses={**_AUTH_ERRORS, 400: {"model": ErrorDetail, "description": "Invalid request."}})
def authorize_decide(body: AiConsentRequest, request: Request, _: None = Depends(requires("users.read_self"))):
    """Records the user's decision and returns where to send the browser:
    back to the app with a one-time code, or with access_denied."""
    user = get_me(request)
    try:
        with get_pg_conn() as conn:
            cur = conn.cursor()
            req = oauth.check_authorization_request(cur, {k: str(v) for k, v in (body.params or {}).items()})
            if body.decision != "allow":
                return AiConsentResult(redirect_to=oauth.redirect_with(req["redirect_uri"], {
                    "error": "access_denied", "state": req.get("state"), "iss": oauth.base_url()}))
            _require_ai_access(user)
            code = oauth.issue_code(cur, request=req, user_id=str(user["id"]))
            oauth.cleanup(cur)
    except OAuthError as e:
        _oauth_error_response(e)
    _record("ai_app_connect", {"client": req["client"]["name"]}, actor=str(user["id"]))
    return AiConsentResult(redirect_to=oauth.redirect_with(req["redirect_uri"], {
        "code": code, "state": req.get("state"), "iss": oauth.base_url()}))


# ── OAuth protocol endpoints (public) ────────────────────────────────────

def _no_store(content: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(status_code=status, content=content,
                        headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


async def _form(request: Request) -> dict:
    raw = (await request.body()).decode("utf-8", "replace")
    return {k: v[0] for k, v in urllib.parse.parse_qs(raw, keep_blank_values=True).items()}


# Failed token requests per address before 429 (codes and refresh tokens
# are 256-bit random; this only stops a flood from costing queries).
_TOKEN_FAILURES = limits.Failures(max_failures=30, window_s=60)
DCR_PER_ADDRESS_PER_DAY = 20


def _too_many(description: str) -> JSONResponse:
    return JSONResponse(status_code=429, content={"error": "temporarily_unavailable",
                                                  "error_description": description},
                        headers={"Cache-Control": "no-store", "Retry-After": "60"})


@router.post("/oauth/token", include_in_schema=False)
async def oauth_token(request: Request):
    ip = limits.client_ip(request)
    if _TOKEN_FAILURES.blocked(ip):
        return _too_many("Too many failed token requests. Wait a minute.")
    form = await _form(request)
    grant_type = form.get("grant_type")
    result, err = None, None
    with get_pg_conn() as conn:
        cur = conn.cursor()
        try:
            if grant_type == "authorization_code":
                result = oauth.exchange_code(cur, form)
            elif grant_type == "refresh_token":
                result = tokens.rotate_refresh_token(cur, form.get("refresh_token") or "", form.get("client_id") or "")
                if result is None:
                    err = OAuthError("invalid_grant", "The refresh token is invalid, expired or revoked.")
            else:
                err = OAuthError("unsupported_grant_type", "Use authorization_code or refresh_token.")
        except OAuthError as e:
            # Caught inside the transaction so what it recorded (a used code,
            # a revoked grant) is kept.
            err = e
    if err is not None:
        _TOKEN_FAILURES.record(ip)
        return _no_store({"error": err.error, "error_description": err.description}, err.status)
    return _no_store(result)


@router.post("/oauth/register", include_in_schema=False)
async def oauth_register(request: Request):
    try:
        body = await request.json()
    except ValueError:
        return _no_store({"error": "invalid_client_metadata", "error_description": "Expected JSON."}, 400)
    # Per address first, so one sender can't use up the day's registrations.
    if limits.over_limit(f"dcr:{limits.client_ip(request)}", DCR_PER_ADDRESS_PER_DAY, 86_400):
        return _too_many("Too many registrations from this address today.")
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM ai_oauth_clients WHERE kind = 'dcr' AND created_at > now() - interval '1 day'")
        if cur.fetchone()[0] >= 500:
            return _no_store({"error": "temporarily_unavailable",
                              "error_description": "Too many registrations today."}, 429)
        try:
            result = oauth.register_client(cur, body)
        except OAuthError as e:
            return _no_store({"error": e.error, "error_description": e.description}, e.status)
    return _no_store(result, 201)


@router.post("/oauth/revoke", include_in_schema=False)
async def oauth_revoke(request: Request):
    form = await _form(request)
    if form.get("token"):
        with get_pg_conn() as conn:
            tokens.revoke_token(conn.cursor(), form["token"])
    return _no_store({})


@wellknown_router.get("/.well-known/oauth-protected-resource")
@wellknown_router.get("/.well-known/oauth-protected-resource/mcp")
def well_known_resource():
    return JSONResponse(oauth.protected_resource_metadata())


@wellknown_router.get("/.well-known/oauth-authorization-server")
def well_known_authorization_server():
    return JSONResponse(oauth.authorization_server_metadata())


# ── A person's AI access (System → Users, mcp.manage) ────────────────────

def _user_row(cur, user_id: str) -> dict:
    if not tokens.is_uuid(user_id):
        raise HTTPException(404, "No such user.")
    cur.execute("SELECT * FROM users WHERE id = %s::uuid", (user_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "No such user.")
    return dict(row)


def _pick(value) -> AiPick:
    return AiPick(all=True, ids=[]) if value is None else AiPick(all=False, ids=sorted(value or []))


def _settings(cur, row: dict) -> AiUserSettings:
    uid = str(row["id"])
    picked_plugins = policy._picked(row.get("ai_plugins", []))
    picked_conns = policy._picked(row.get("ai_connections", []))
    plugin_choices = [
        AiChoice(id=p.id, name=p.name, picked=picked_plugins is None or p.id in picked_plugins)
        for p in _plugin_refs(policy.plugins_user_can_use(row))
    ]
    connection_choices = [
        AiChoice(id=c["id"], name=c["name"], engine=c["engine"], picked=picked_conns is None or c["id"] in picked_conns)
        for c in policy.queryable_connections(row)
    ]
    return AiUserSettings(
        user_id=uid, name=row.get("name"), email=row["email"], role=row["role"], is_active=bool(row.get("is_active")),
        ai_access=bool(row.get("ai_access")), by_role=policy.ai_access_by_role(row),
        plugins=_pick(row.get("ai_plugins", [])), connections=_pick(row.get("ai_connections", [])),
        plugin_choices=plugin_choices, connection_choices=connection_choices,
        apps=_apps(cur, uid), api_keys=_key_count(cur, uid),
    )


@router.get("/users/{user_id}", operation_id="ai.users.get", response_model=AiUserSettings,
            summary="A person's AI access: on or off, and which plugins and connections AI may use",
            responses={**_AUTH_ERRORS, 404: {"model": ErrorDetail, "description": "No such user."}})
def get_user_ai(user_id: str, request: Request, _: None = Depends(requires("mcp.manage"))):
    """What the AI access dialog in System → Users shows for one person."""
    with get_pg_conn() as conn:
        cur = dict_cursor(conn)
        return _settings(cur, _user_row(cur, user_id))


@router.put("/users/{user_id}", operation_id="ai.users.set", response_model=AiUserSettings,
            summary="Turn a person's AI access on or off and pick what AI may use",
            responses={**_AUTH_ERRORS, 400: {"model": ErrorDetail, "description": "Not available to this person."},
                       404: {"model": ErrorDetail, "description": "No such user."}})
def set_user_ai(user_id: str, body: AiUserSettingsRequest, request: Request,
                _: None = Depends(requires("mcp.manage"))):
    """Plugins and connections are picked from those the person may use.
    "All" includes ones added later. Turning access off disconnects their
    AI apps; their API keys stop working for AI at once."""
    with get_pg_conn() as conn:
        cur = dict_cursor(conn)
        row = _user_row(cur, user_id)
        usable_plugins = policy.plugins_user_can_use(row)
        usable_conns = {c["id"] for c in policy.queryable_connections(row)}
        bad = ([] if body.plugins.all else sorted(set(body.plugins.ids) - usable_plugins)) + \
              ([] if body.connections.all else sorted(set(body.connections.ids) - usable_conns))
        if bad:
            raise HTTPException(400, f"Not available to this person: {', '.join(bad)}.")
        plugins = None if body.plugins.all else sorted(set(body.plugins.ids) & usable_plugins)
        conns = None if body.connections.all else sorted(set(body.connections.ids) & usable_conns)
        cur.execute("UPDATE users SET ai_access = %s, ai_plugins = %s, ai_connections = %s, updated_at = now() "
                    "WHERE id = %s::uuid", (body.ai_access, plugins, conns, user_id))
        if not body.ai_access and not policy.ai_access_by_role(row):
            tokens.revoke_user_grants(cur, user_id, keys=False)
        out = _settings(cur, _user_row(cur, user_id))
    _record("ai_access_set", {"user_id": user_id, "email": row["email"], "ai_access": body.ai_access,
                              "plugins": plugins if plugins is not None else "all",
                              "connections": conns if conns is not None else "all"},
            actor=str(get_me(request).get("id") or "") or None)
    return out
