"""Optional expiry for API keys and AI connections: a per-key choice, and
server caps (NOUSVIZ_API_KEY_MAX_DAYS, NOUSVIZ_AI_CONNECTION_MAX_DAYS)
enforced wherever a key or connection is checked. No database: queries
are recorded. A live check runs against a dev database by hand."""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import credential_expiry as ce  # noqa: E402

NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)


def test_a_new_key_gets_the_days_chosen_within_the_cap(monkeypatch):
    monkeypatch.delenv("NOUSVIZ_API_KEY_MAX_DAYS", raising=False)
    assert ce.key_expires_at(None, NOW) is None
    assert ce.key_expires_at(30, NOW) == NOW + timedelta(days=30)
    monkeypatch.setenv("NOUSVIZ_API_KEY_MAX_DAYS", "90")
    assert ce.key_expires_at(None, NOW) == NOW + timedelta(days=90)      # "never" becomes the cap
    assert ce.key_expires_at(365, NOW) == NOW + timedelta(days=90)
    assert ce.key_expires_at(30, NOW) == NOW + timedelta(days=30)
    for bad in ("0", "-3", "soon"):
        monkeypatch.setenv("NOUSVIZ_API_KEY_MAX_DAYS", bad)
        assert ce.api_key_max_days() is None


def test_the_shown_expiry_is_the_earlier_of_the_two():
    made = NOW - timedelta(days=10)
    assert ce.effective(None, made, None) is None
    assert ce.effective(None, made, 30) == made + timedelta(days=30)
    assert ce.effective(NOW + timedelta(days=5), made, 30) == NOW + timedelta(days=5)
    assert ce.effective(NOW + timedelta(days=50), made, 30) == made + timedelta(days=30)


class _Cur:
    def __init__(self, row=None):
        self.row, self.seen = row, []

    def execute(self, sql, params=None):
        self.seen.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.row


class _Conn:
    def __init__(self, cur): self.cur = cur
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def cursor(self, *a, **k): return self.cur


def test_keys_and_connections_are_checked_against_both_expiries(monkeypatch):
    from apps.api.src import db
    from apps.api.src.ai import tokens
    monkeypatch.setenv("NOUSVIZ_API_KEY_MAX_DAYS", "90")
    monkeypatch.setenv("NOUSVIZ_AI_CONNECTION_MAX_DAYS", "30")
    cur = _Cur()
    monkeypatch.setattr(db, "get_pg_conn", lambda: _Conn(cur))
    monkeypatch.setattr(db, "dict_cursor", lambda conn: cur)
    assert tokens.verify_bearer("nv_" + "k" * 40) is None
    sql, params = cur.seen[-1]
    assert "(k.expires_at IS NULL OR k.expires_at > now())" in sql and params[-2:] == (90, 90)
    assert "k.created_at > now() - make_interval(days => %s::int)" in sql
    assert tokens.verify_bearer("nva_" + "t" * 40) is None
    sql, params = cur.seen[-1]
    assert "g.created_at > now() - make_interval(days => %s::int)" in sql and params[-2:] == (30, 30)


def test_shared_keys_are_checked_against_both_expiries(monkeypatch):
    from apps.api.src import db
    from apps.api.src.middleware import auth
    monkeypatch.setenv("NOUSVIZ_API_KEY_MAX_DAYS", "90")
    cur = _Cur()
    monkeypatch.setattr(db, "get_pg_conn", lambda: _Conn(cur))
    assert auth._verify_api_key("nv_x") is None
    sql, params = cur.seen[-1]
    assert "(k.expires_at IS NULL OR k.expires_at > now())" in sql and params[1:] == (90, 90)


def test_an_expired_connection_cant_refresh_and_isnt_revoked_for_it(monkeypatch):
    from apps.api.src.ai import tokens
    monkeypatch.setenv("NOUSVIZ_AI_CONNECTION_MAX_DAYS", "30")
    revoked = []
    monkeypatch.setattr(tokens, "revoke_grant", lambda cur, g, a: revoked.append(g))
    # grant, token revoked, token expired, grant revoked, client, scopes, active, alive
    cur = _Cur(("g1", None, False, None, "app", ["read"], True, False))
    assert tokens.rotate_refresh_token(cur, "nvr_x", "app") is None
    assert revoked == [] and len(cur.seen) == 1            # no claim, no new tokens
    assert cur.seen[0][1][:2] == (30, 30)


def test_creating_a_key_takes_only_the_offered_choices(monkeypatch):
    from apps.api.src.routes import settings
    monkeypatch.setattr(settings, "_key_caller", lambda r: ("u1", False))
    monkeypatch.setattr(settings, "_ensure_api_keys_table", lambda: None)
    with pytest.raises(HTTPException) as e:
        asyncio.run(settings.create_api_key(settings.CreateKeyRequest(name="k", expires_in_days=7), SimpleNamespace(), None))
    assert e.value.status_code == 400 and "30, 90 or 365" in e.value.detail
