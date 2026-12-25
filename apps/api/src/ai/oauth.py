"""NousViz as an OAuth 2.1 authorization server for AI apps (B358).

Follows the MCP authorization spec:

* Protected Resource Metadata (RFC 9728) names this server as the
  authorization server for ``/mcp``.
* Authorization Server Metadata (RFC 8414) lists the endpoints.
* Apps identify themselves with a Client ID Metadata Document (an https URL
  that serves their metadata, preferred) or Dynamic Client Registration
  (RFC 7591, still used by many clients). Both are public clients.
* Authorization code + PKCE (S256 only). Codes live 5 minutes, once.

The consent screen is a web-app page (/oauth/authorize) that calls the API
with the user's session: an app can only ever get what its user approves.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import ipaddress
import json
import logging
import re
import secrets
import socket
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from .tokens import hash_token, normalise_scopes

logger = logging.getLogger("nousviz.ai.oauth")

CODE_TTL = timedelta(minutes=5)
CIMD_REFRESH = timedelta(hours=24)
CIMD_MAX_BYTES = 64 * 1024

# Custom URL schemes apps may redirect to (RFC 8252 private-use schemes,
# e.g. cursor://). Schemes that run code or read files never are.
_FORBIDDEN_SCHEMES = {"javascript", "data", "file", "vbscript", "about", "blob", "ftp", "ws", "wss"}


class OAuthError(Exception):
    """An error for the client: `error` is the RFC 6749 code."""

    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(description)
        self.error = error
        self.description = description
        self.status = status


# ── URLs ─────────────────────────────────────────────────────────────────

def base_url() -> str:
    from .._env import public_base_url
    return public_base_url().rstrip("/")


def mcp_url() -> str:
    return f"{base_url()}/mcp"


def resource_metadata_url() -> str:
    return f"{base_url()}/.well-known/oauth-protected-resource/mcp"


def protected_resource_metadata() -> dict:
    return {
        "resource": mcp_url(),
        "authorization_servers": [base_url()],
        "scopes_supported": ["read", "dashboards"],
        "bearer_methods_supported": ["header"],
        "resource_name": "NousViz",
    }


def authorization_server_metadata() -> dict:
    base = base_url()
    return {
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/api/ai/oauth/token",
        "registration_endpoint": f"{base}/api/ai/oauth/register",
        "revocation_endpoint": f"{base}/api/ai/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": ["read", "dashboards"],
        "client_id_metadata_document_supported": True,
    }


# ── Redirect URIs ────────────────────────────────────────────────────────

def _is_loopback_host(host: str) -> bool:
    return host in ("localhost", "127.0.0.1", "::1", "[::1]")


def valid_redirect_uri(uri: str) -> bool:
    """https anywhere, http only to this machine (native apps), or an app's
    private-use scheme such as cursor://."""
    if not isinstance(uri, str) or len(uri) > 2000 or "#" in uri:
        return False
    parts = urllib.parse.urlsplit(uri)
    scheme = parts.scheme.lower()
    if scheme == "https":
        return bool(parts.hostname)
    if scheme == "http":
        return _is_loopback_host((parts.hostname or "").lower())
    return bool(re.fullmatch(r"[a-z][a-z0-9+.-]{2,}", scheme)) and scheme not in _FORBIDDEN_SCHEMES


def redirect_uri_matches(requested: str, registered: list[str]) -> bool:
    """Exact match, except a loopback redirect may use any port (RFC 8252
    §7.3: native apps pick a free port when they start)."""
    if requested in registered:
        return True
    r = urllib.parse.urlsplit(requested)
    if r.scheme != "http" or not _is_loopback_host((r.hostname or "").lower()):
        return False
    for uri in registered:
        g = urllib.parse.urlsplit(uri)
        if (g.scheme == "http" and (g.hostname or "").lower() == (r.hostname or "").lower()
                and g.path == r.path and g.query == r.query):
            return True
    return False


# ── Clients ──────────────────────────────────────────────────────────────

def _client_row(cur, client_id: str) -> Optional[dict]:
    cur.execute(
        "SELECT client_id, kind, name, redirect_uris, metadata, created_at FROM ai_oauth_clients WHERE client_id = %s",
        (client_id,),
    )
    row = cur.fetchone()
    if not row:
        return None
    return {"client_id": row[0], "kind": row[1], "name": row[2], "redirect_uris": list(row[3] or []),
            "metadata": row[4] or {}, "created_at": row[5]}


def register_client(cur, body: dict) -> dict:
    """RFC 7591 dynamic registration of a public client."""
    if not isinstance(body, dict):
        raise OAuthError("invalid_client_metadata", "Expected a JSON object.")
    uris = body.get("redirect_uris")
    if not isinstance(uris, list) or not uris or len(uris) > 10:
        raise OAuthError("invalid_redirect_uri", "redirect_uris must list 1 to 10 URIs.")
    bad = [u for u in uris if not valid_redirect_uri(u)]
    if bad:
        raise OAuthError("invalid_redirect_uri", f"Redirect URI not allowed: {bad[0]!r}.")
    method = body.get("token_endpoint_auth_method", "none")
    if method != "none":
        raise OAuthError("invalid_client_metadata", "Only public clients (token_endpoint_auth_method none) are supported.")
    name = str(body.get("client_name") or "AI app").strip()[:100] or "AI app"
    client_id = "dcr_" + secrets.token_urlsafe(18)
    meta = {k: body[k] for k in ("client_uri", "logo_uri", "software_id", "software_version") if isinstance(body.get(k), str)}
    cur.execute(
        "INSERT INTO ai_oauth_clients (client_id, kind, name, redirect_uris, metadata) VALUES (%s, 'dcr', %s, %s, %s)",
        (client_id, name, uris, json.dumps(meta)),
    )
    return {
        "client_id": client_id,
        "client_id_issued_at": int(datetime.now(timezone.utc).timestamp()),
        "client_name": name,
        "redirect_uris": uris,
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
    }


def _public_ip(host: str, port: int = 443) -> Optional[str]:
    """An address of `host` to connect to, if every address it resolves to
    is a public one (no SSRF into the server's own network); else None."""
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError:
        return None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            return None
    return infos[0][4][0] if infos else None


def _public_address(host: str) -> bool:
    return _public_ip(host) is not None


class _PinnedHTTPS(http.client.HTTPSConnection):
    """https to `host`, connecting to the address that was checked. Looking
    the name up again to connect would let a DNS server answer with an
    internal address the second time (DNS rebinding)."""

    def __init__(self, host: str, ip: str, port: int, timeout: float):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def _pinned_get(url: str, timeout: float = 5) -> bytes:
    parts = urllib.parse.urlsplit(url)
    port = parts.port or 443
    ip = _public_ip(parts.hostname, port)
    if ip is None:
        raise OAuthError("invalid_client", "client_id URL does not resolve to a public address.")
    conn = _PinnedHTTPS(parts.hostname, ip, port, timeout)
    try:
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        conn.request("GET", path, headers={"Accept": "application/json", "User-Agent": "NousViz"})
        res = conn.getresponse()
        if res.status != 200:   # redirects are not followed
            raise OAuthError("invalid_client", f"The app's metadata answered HTTP {res.status}.")
        return res.read(CIMD_MAX_BYTES + 1)
    finally:
        conn.close()


def fetch_client_metadata(url: str, *, opener=None) -> dict:
    """Fetch and check a Client ID Metadata Document. https only, public
    addresses only, no redirects, 64 KB, 5 seconds."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.fragment or parts.username or parts.password:
        raise OAuthError("invalid_client", "client_id URL must be a plain https URL.")
    try:
        if opener is None:
            raw = _pinned_get(url)
        else:   # tests
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "NousViz"})
            with opener(req, timeout=5) as res:
                raw = res.read(CIMD_MAX_BYTES + 1)
    except OAuthError:
        raise
    except Exception as e:  # noqa: BLE001
        raise OAuthError("invalid_client", f"Couldn't read the app's metadata ({e.__class__.__name__}).")
    if len(raw) > CIMD_MAX_BYTES:
        raise OAuthError("invalid_client", "The app's metadata document is too large.")
    try:
        doc = json.loads(raw)
    except ValueError:
        raise OAuthError("invalid_client", "The app's metadata document isn't JSON.")
    if not isinstance(doc, dict) or doc.get("client_id") != url:
        raise OAuthError("invalid_client", "The app's metadata document doesn't name this client_id.")
    uris = doc.get("redirect_uris")
    if not isinstance(uris, list) or not uris or not all(valid_redirect_uri(u) for u in uris):
        raise OAuthError("invalid_client", "The app's metadata document has no usable redirect_uris.")
    if doc.get("token_endpoint_auth_method", "none") not in ("none",):
        raise OAuthError("invalid_client", "Only public clients are supported.")
    return doc


def resolve_client(cur, client_id: str, *, fetch=fetch_client_metadata) -> dict:
    """The client for `client_id`: a stored DCR client, or a CIMD URL whose
    document is fetched (and re-fetched daily)."""
    if not isinstance(client_id, str) or not client_id or len(client_id) > 2000:
        raise OAuthError("invalid_client", "Missing client_id.")
    row = _client_row(cur, client_id)
    if client_id.startswith("https://"):
        fresh = row and row["metadata"].get("_fetched_at") and (
            datetime.now(timezone.utc) - datetime.fromisoformat(row["metadata"]["_fetched_at"]) < CIMD_REFRESH)
        if fresh:
            return row
        doc = fetch(client_id)
        name = str(doc.get("client_name") or urllib.parse.urlsplit(client_id).hostname or "AI app")[:100]
        meta = {k: doc[k] for k in ("client_uri", "logo_uri") if isinstance(doc.get(k), str)}
        meta["_fetched_at"] = datetime.now(timezone.utc).isoformat()
        cur.execute(
            """
            INSERT INTO ai_oauth_clients (client_id, kind, name, redirect_uris, metadata, last_seen_at)
            VALUES (%s, 'cimd', %s, %s, %s, now())
            ON CONFLICT (client_id) DO UPDATE SET name = EXCLUDED.name, redirect_uris = EXCLUDED.redirect_uris,
                metadata = EXCLUDED.metadata, last_seen_at = now()
            """,
            (client_id, name, doc["redirect_uris"], json.dumps(meta)),
        )
        return _client_row(cur, client_id)
    if not row or row["kind"] == "key":
        raise OAuthError("invalid_client", "Unknown client. Ask the app to register again.")
    return row


# ── Authorization requests ───────────────────────────────────────────────

def check_authorization_request(cur, q: dict, *, fetch=fetch_client_metadata) -> dict:
    """Validate an /oauth/authorize request. Errors about the client or its
    redirect URI must be shown to the user, never redirected (RFC 6749 §4.1.2.1)."""
    client = resolve_client(cur, q.get("client_id") or "", fetch=fetch)
    redirect_uri = q.get("redirect_uri") or ""
    if not redirect_uri or not redirect_uri_matches(redirect_uri, client["redirect_uris"]):
        raise OAuthError("invalid_request", "This app's redirect address isn't registered.")
    redirectable = {"client": client, "redirect_uri": redirect_uri, "state": q.get("state")}
    if q.get("response_type") != "code":
        raise _redirect_error(redirectable, "unsupported_response_type", "Only response_type=code is supported.")
    challenge = q.get("code_challenge") or ""
    if q.get("code_challenge_method") != "S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", challenge):
        raise _redirect_error(redirectable, "invalid_request", "PKCE with S256 is required.")
    resource = q.get("resource")
    if resource and resource.rstrip("/") not in (mcp_url(), base_url()):
        raise _redirect_error(redirectable, "invalid_target", "This server only issues tokens for its own MCP endpoint.")
    scopes = normalise_scopes((q.get("scope") or "").split())
    return {**redirectable, "code_challenge": challenge, "scopes": scopes, "resource": resource or mcp_url()}


class RedirectableError(OAuthError):
    def __init__(self, request: dict, error: str, description: str):
        super().__init__(error, description)
        self.request = request


def _redirect_error(request: dict, error: str, description: str) -> RedirectableError:
    return RedirectableError(request, error, description)


def redirect_with(redirect_uri: str, params: dict) -> str:
    params = {k: v for k, v in params.items() if v is not None}
    sep = "&" if urllib.parse.urlsplit(redirect_uri).query else "?"
    return redirect_uri + sep + urllib.parse.urlencode(params)


def issue_code(cur, *, request: dict, user_id: str) -> str:
    code = secrets.token_urlsafe(32)
    cur.execute(
        """
        INSERT INTO ai_oauth_codes (code_hash, client_id, user_id, redirect_uri, code_challenge, scopes,
                                    resource, expires_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (hash_token(code), request["client"]["client_id"], user_id, request["redirect_uri"],
         request["code_challenge"], request["scopes"], request["resource"],
         datetime.now(timezone.utc) + CODE_TTL),
    )
    return code


def pkce_matches(verifier: str, challenge: str) -> bool:
    if not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier or ""):
        return False
    digest = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return secrets.compare_digest(digest, challenge)


def exchange_code(cur, form: dict) -> dict:
    """authorization_code grant: one use, PKCE, same client and redirect."""
    from .tokens import create_oauth_grant
    code = form.get("code") or ""
    cur.execute(
        """
        SELECT a.client_id, a.user_id::text, a.redirect_uri, a.code_challenge, a.scopes,
               a.expires_at < now(), a.used_at, c.name, u.is_active
        FROM ai_oauth_codes a JOIN ai_oauth_clients c ON c.client_id = a.client_id JOIN users u ON u.id = a.user_id
        WHERE a.code_hash = %s
        """,
        (hash_token(code),),
    )
    row = cur.fetchone()
    if not row:
        raise OAuthError("invalid_grant", "Unknown or expired code.")
    client_id, user_id, redirect_uri, challenge, scopes, expired, used_at, client_name, active = row
    if used_at is not None:
        _revoke_app_grants(cur, user_id, client_id)
        raise OAuthError("invalid_grant", "This code was already used.")
    # Claim the code in one step: of two requests using it at once, only one
    # goes on; the other is treated as a second use.
    cur.execute("UPDATE ai_oauth_codes SET used_at = now() WHERE code_hash = %s AND used_at IS NULL "
                "RETURNING code_hash", (hash_token(code),))
    if cur.fetchone() is None:
        _revoke_app_grants(cur, user_id, client_id)
        raise OAuthError("invalid_grant", "This code was already used.")
    if expired or not active:
        raise OAuthError("invalid_grant", "Unknown or expired code.")
    if form.get("client_id") != client_id:
        raise OAuthError("invalid_grant", "The code was issued to another client.")
    if form.get("redirect_uri") and form.get("redirect_uri") != redirect_uri:
        raise OAuthError("invalid_grant", "redirect_uri differs from the authorization request.")
    if not pkce_matches(form.get("code_verifier") or "", challenge):
        raise OAuthError("invalid_grant", "PKCE verification failed.")
    return create_oauth_grant(cur, user_id=user_id, client_id=client_id, client_name=client_name,
                              scopes=list(scopes))


def _revoke_app_grants(cur, user_id: str, client_id: str) -> None:
    """A code used twice was intercepted: end what the first use created."""
    from .tokens import revoke_grant
    cur.execute("SELECT id::text FROM ai_oauth_grants WHERE user_id = %s::uuid AND client_id = %s "
                "AND revoked_at IS NULL", (user_id, client_id))
    for (gid,) in cur.fetchall():
        revoke_grant(cur, gid, None)


def cleanup(cur) -> None:
    """Drop used or expired codes, and registered clients never used for a
    month (DCR lets anyone register; this keeps the table small)."""
    cur.execute("DELETE FROM ai_oauth_codes WHERE expires_at < now() - interval '1 day'")
    cur.execute(
        """
        DELETE FROM ai_oauth_clients c
        WHERE c.kind = 'dcr' AND c.created_at < now() - interval '30 days'
          AND NOT EXISTS (SELECT 1 FROM ai_oauth_grants g WHERE g.client_id = c.client_id)
        """
    )


def client_summary(client: dict) -> dict[str, Any]:
    """What the consent screen shows about an app."""
    host = None
    if client["client_id"].startswith("https://"):
        host = urllib.parse.urlsplit(client["client_id"]).hostname
    return {
        "name": client["name"],
        "kind": client["kind"],
        "verified_host": host,     # CIMD: the app proved it controls this host
        "redirect_host": None,
    }
