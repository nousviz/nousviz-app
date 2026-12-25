"""Credentials of AI apps (B358).

Two ways in, both read-only and both limited to what the person's AI may see:

* **Sign-in (OAuth).** One grant per connected app; its tokens:

  * ``nva_…`` access token, 1 hour. Apps refresh it on their own.
  * ``nvr_…`` refresh token. It doesn't expire, so an app stays connected
    until it is disconnected. It is replaced on every use, and a reused one
    revokes the whole grant, because it was copied.

* **API key** (``nv_…``) from Settings → Security, for apps and servers that
  can't sign in. A key that belongs to a person works here; keys without an
  owner don't. Keys don't expire; revoke one to stop it.

Only SHA-256 hashes are stored: tokens are 256-bit random, so a slow hash
adds nothing. Checking a token is one indexed query; "last used" is written
at most once a minute per grant or key. Nothing is cached across requests,
so a revoked grant or key, or AI access taken away, stops working at once
on every worker.
"""
from __future__ import annotations

import hashlib
import secrets
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

ACCESS_TTL = timedelta(hours=1)
REFRESH_TTL: Optional[timedelta] = None   # until disconnected

# Scopes an app may hold, and the permissions each one lets through. A
# token never exceeds its user's role: permission = role ∩ scopes.
SCOPES: dict[str, frozenset[str]] = {
    "read": frozenset({
        "users.read_self", "plugins.read", "dashboards.read", "data.query", "datasets.read",
        "query.run", "alerts.read", "annotations.read", "notes.read", "fusions.read", "shares.read",
    }),
    # create dashboards for the person, and change the ones the AI
    # made (mcp/dashboards.py). Needs the role's dashboards.write too.
    "dashboards": frozenset({"dashboards.write"}),
}
# What a sign-in gets when the app asks for no known scope, and what a
# personal API key carries. Grants made before this scope existed keep "read" only.
DEFAULT_SCOPES = ("read", "dashboards")

_PREFIXES = {"access": "nva_", "refresh": "nvr_"}
API_KEY_PREFIX = "nv_"

# Columns of the user row an AI request carries (policy reads ai_*).
USER_COLUMNS = "u.id AS user_id, u.email, u.name, u.role, u.is_active, u.ai_access, u.ai_plugins, u.ai_connections"


def is_uuid(value) -> bool:
    """`value` is a UUID string. IDs from a request are checked with this
    before they are compared as uuid (comparing ``id::text`` instead would
    stop Postgres from using the index)."""
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError, AttributeError):
        return False


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_token(kind: str) -> str:
    return _PREFIXES[kind] + secrets.token_urlsafe(32)


def looks_like_ai_token(raw: str) -> bool:
    """An access token or an API key (refresh tokens only go to /token)."""
    return isinstance(raw, str) and (raw.startswith("nva_") or raw.startswith(API_KEY_PREFIX))


def normalise_scopes(requested: Optional[Iterable[str]]) -> list[str]:
    """Known scopes only; none requested means the defaults."""
    got = [s for s in (requested or []) if s in SCOPES]
    return sorted(set(got) or set(DEFAULT_SCOPES))


def scope_permissions(scopes: Iterable[str]) -> frozenset[str]:
    out: set[str] = set()
    for s in scopes:
        out |= SCOPES.get(s, frozenset())
    return frozenset(out)


@dataclass(frozen=True)
class AiPrincipal:
    """Who an AI request acts for, and within what."""
    user: dict
    grant_id: str            # an OAuth grant id, or "key:<api key id>"
    grant_kind: str          # oauth | key
    client_id: str
    client_name: str
    scopes: frozenset[str]

    def allows(self, permission: str) -> bool:
        """The user's role holds `permission` and the grant's scopes let it through."""
        if permission not in scope_permissions(self.scopes):
            return False
        from ..rbac.permissions import role_has_permission
        return role_has_permission(self.user.get("role") or "", permission)


# ── Sign-in grants and tokens ────────────────────────────────────────────

def _insert_token(cur, grant_id: str, kind: str, ttl: Optional[timedelta]) -> tuple[str, Optional[datetime]]:
    raw = new_token(kind)
    expires = datetime.now(timezone.utc) + ttl if ttl else None
    cur.execute(
        "INSERT INTO ai_oauth_tokens (token_hash, grant_id, kind, prefix, expires_at) VALUES (%s, %s, %s, %s, %s)",
        (hash_token(raw), grant_id, kind, raw[:12], expires),
    )
    return raw, expires


def create_oauth_grant(cur, *, user_id: str, client_id: str, client_name: str, scopes: list[str]) -> dict:
    """A new connection for an app, replacing the user's earlier connection
    of the same app (reconnecting doesn't pile up entries). Returns the
    first access and refresh tokens."""
    cur.execute(
        "UPDATE ai_oauth_grants SET revoked_at = now() WHERE user_id = %s AND client_id = %s AND revoked_at IS NULL",
        (user_id, client_id),
    )
    cur.execute(
        "INSERT INTO ai_oauth_grants (user_id, client_id, name, scopes) VALUES (%s, %s, %s, %s) RETURNING id::text",
        (user_id, client_id, client_name, scopes),
    )
    grant_id = cur.fetchone()[0]
    return issue_oauth_tokens(cur, grant_id, scopes)


def issue_oauth_tokens(cur, grant_id: str, scopes: list[str]) -> dict:
    access, _ = _insert_token(cur, grant_id, "access", ACCESS_TTL)
    refresh, _ = _insert_token(cur, grant_id, "refresh", REFRESH_TTL)
    return {
        "access_token": access,
        "token_type": "Bearer",
        "expires_in": int(ACCESS_TTL.total_seconds()),
        "refresh_token": refresh,
        "scope": " ".join(scopes),
    }


def rotate_refresh_token(cur, raw_refresh: str, client_id: str) -> Optional[dict]:
    """Exchange a refresh token for new tokens. A refresh token that was
    already used means it was copied: the whole grant is revoked."""
    from ..credential_expiry import ai_connection_max_days, connection_alive
    cap = ai_connection_max_days()
    cur.execute(
        f"""
        SELECT t.grant_id::text, t.revoked_at, t.expires_at < now(), g.revoked_at, g.client_id, g.scopes,
               u.is_active, {connection_alive("g")}
        FROM ai_oauth_tokens t JOIN ai_oauth_grants g ON g.id = t.grant_id JOIN users u ON u.id = g.user_id
        WHERE t.token_hash = %s AND t.kind = 'refresh'
        """,
        (cap, cap, hash_token(raw_refresh)),
    )
    row = cur.fetchone()
    if not row:
        return None
    grant_id, token_revoked, expired, grant_revoked, grant_client, scopes, active, alive = row
    # Past NOUSVIZ_AI_CONNECTION_MAX_DAYS: the app must be connected again.
    expired = expired or not alive
    if grant_client != client_id:
        return None
    if token_revoked is not None:
        revoke_grant(cur, grant_id, None)
        return None
    if expired or grant_revoked is not None or not active:
        return None
    # Claim the token in one step: of two requests using it at the same
    # moment, only one gets new tokens. The other gets invalid_grant; it
    # doesn't end the connection, since apps that refresh in parallel do
    # this. A token used again later was copied: see token_revoked above.
    cur.execute("UPDATE ai_oauth_tokens SET revoked_at = now(), used_at = now() "
                "WHERE token_hash = %s AND revoked_at IS NULL RETURNING token_hash",
                (hash_token(raw_refresh),))
    if cur.fetchone() is None:
        return None
    return issue_oauth_tokens(cur, grant_id, list(scopes))


def revoke_grant(cur, grant_id: str, actor_id: Optional[str]) -> bool:
    cur.execute(
        "UPDATE ai_oauth_grants SET revoked_at = now(), revoked_by = %s WHERE id = %s::uuid AND revoked_at IS NULL "
        "RETURNING id",
        (actor_id, grant_id),
    )
    hit = cur.fetchone() is not None
    cur.execute("UPDATE ai_oauth_tokens SET revoked_at = now() WHERE grant_id = %s::uuid AND revoked_at IS NULL",
                (grant_id,))
    return hit


def revoke_user_grants(cur, user_id: str, *, keys: bool = True) -> None:
    """Disconnect every AI app of a user and, unless keys=False, revoke their
    API keys (deactivation, deletion)."""
    # Plain UPDATEs, so this works with tuple and dict cursors alike.
    cur.execute(
        "UPDATE ai_oauth_tokens SET revoked_at = now() WHERE revoked_at IS NULL AND grant_id IN "
        "(SELECT id FROM ai_oauth_grants WHERE user_id = %s::uuid AND revoked_at IS NULL)",
        (str(user_id),),
    )
    cur.execute("UPDATE ai_oauth_grants SET revoked_at = now() WHERE user_id = %s::uuid AND revoked_at IS NULL",
                (str(user_id),))
    if keys:
        cur.execute("UPDATE api_keys SET revoked_at = now() WHERE user_id = %s::uuid AND revoked_at IS NULL",
                    (str(user_id),))


def revoke_token(cur, raw: str) -> None:
    """RFC 7009: revoke one token; revoking a refresh token ends its grant."""
    cur.execute("SELECT grant_id::text, kind FROM ai_oauth_tokens WHERE token_hash = %s", (hash_token(raw),))
    row = cur.fetchone()
    if not row:
        return
    grant_id, kind = row
    if kind == "refresh":
        revoke_grant(cur, grant_id, None)
    else:
        cur.execute("UPDATE ai_oauth_tokens SET revoked_at = now() WHERE token_hash = %s", (hash_token(raw),))


# ── Checking a token ─────────────────────────────────────────────────────

_LAST_USED: dict[str, float] = {}
_LAST_USED_EVERY_S = 60.0


def _due(key: str) -> bool:
    now = time.monotonic()
    if now - _LAST_USED.get(key, 0.0) > _LAST_USED_EVERY_S:
        _LAST_USED[key] = now
        return True
    return False


def _user(row: dict) -> dict:
    return {"id": str(row["user_id"]), "email": row["email"], "name": row["name"], "role": row["role"],
            "is_active": row["is_active"], "ai_access": row["ai_access"],
            "ai_plugins": row["ai_plugins"], "ai_connections": row["ai_connections"]}


def verify_bearer(raw: str) -> Optional[AiPrincipal]:
    """The principal behind an access token or a personal API key, or None.
    Checks the credential, the person (active) and their AI access, live."""
    if not looks_like_ai_token(raw):
        return None
    from ..credential_expiry import ai_connection_max_days, api_key_max_days, connection_alive, key_alive
    from ..db import dict_cursor, get_pg_conn
    with get_pg_conn() as conn:
        cur = dict_cursor(conn)
        if raw.startswith("nva_"):
            cap = ai_connection_max_days()
            cur.execute(
                f"""
                SELECT g.id::text AS grant_id, g.client_id, c.name AS client_name, g.scopes, {USER_COLUMNS}
                FROM ai_oauth_tokens t
                JOIN ai_oauth_grants g ON g.id = t.grant_id
                JOIN ai_oauth_clients c ON c.client_id = g.client_id
                JOIN users u ON u.id = g.user_id
                WHERE t.token_hash = %s AND t.kind = 'access' AND t.revoked_at IS NULL
                  AND (t.expires_at IS NULL OR t.expires_at > now())
                  AND g.revoked_at IS NULL AND u.is_active AND {connection_alive("g")}
                """,
                (hash_token(raw), cap, cap),
            )
            row = cur.fetchone()
            if not row:
                return None
            if _due(row["grant_id"]):
                cur.execute("UPDATE ai_oauth_grants SET last_used_at = now() WHERE id = %s::uuid", (row["grant_id"],))
            principal = AiPrincipal(user=_user(row), grant_id=row["grant_id"], grant_kind="oauth",
                                    client_id=row["client_id"], client_name=row["client_name"],
                                    scopes=frozenset(row["scopes"] or ()))
        else:
            cap = api_key_max_days()
            cur.execute(
                f"""
                SELECT k.id::text AS key_id, k.name AS key_name, {USER_COLUMNS}
                FROM api_keys k JOIN users u ON u.id = k.user_id
                WHERE k.key_hash = %s AND k.revoked_at IS NULL AND u.is_active AND {key_alive("k")}
                """,
                (hash_token(raw), cap, cap),
            )
            row = cur.fetchone()
            if not row:
                return None
            if _due("key:" + row["key_id"]):
                cur.execute("UPDATE api_keys SET last_used_at = now() WHERE id = %s::uuid", (row["key_id"],))
            principal = AiPrincipal(user=_user(row), grant_id="key:" + row["key_id"], grant_kind="key",
                                    client_id="api-key", client_name=row["key_name"],
                                    scopes=frozenset(DEFAULT_SCOPES))
    from .policy import has_ai_access
    return principal if has_ai_access(principal.user) else None
