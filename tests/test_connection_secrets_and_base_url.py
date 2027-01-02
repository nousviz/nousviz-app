"""Connection passwords are encrypted at rest; e-mailed links ignore request headers;
secret-bearing core tables are blocked from /api/query and alert sources."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

KEY = "k" * 40


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setenv("NOUSVIZ_ENCRYPTION_KEY", KEY)


def test_seal_roundtrip_and_hides_plaintext():
    from apps.api.src.connection_secrets import seal_config, reveal_config, is_sealed
    sealed = seal_config({"host": "db", "password": "hunter2"})
    assert is_sealed(sealed["password"]) and "hunter2" not in sealed["password"]
    assert sealed["host"] == "db"
    assert reveal_config(sealed)["password"] == "hunter2"


def test_seal_is_idempotent_and_skips_empty_and_masked():
    from apps.api.src.connection_secrets import seal, MASK
    once = seal("pw")
    assert seal(once) == once
    assert seal("") == "" and seal(MASK) == MASK and seal(None) is None


def test_legacy_plaintext_still_readable():
    from apps.api.src.connection_secrets import reveal_config
    assert reveal_config({"password": "old-plain"})["password"] == "old-plain"
    assert reveal_config({})  == {}


def test_each_seal_uses_a_fresh_nonce():
    from apps.api.src.connection_secrets import seal
    assert seal("same") != seal("same")


def test_base_url_prefers_env_then_cors_then_default(monkeypatch):
    from apps.api.src._env import public_base_url
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://app.example.com/")
    assert public_base_url() == "https://app.example.com"
    monkeypatch.delenv("NOUSVIZ_BASE_URL")
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example.com, http://localhost:5174")
    assert public_base_url() == "https://a.example.com"
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:5174,https://app.example.com")
    assert public_base_url() == "https://app.example.com"   # server: domain is appended after localhost
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    assert public_base_url() == "http://localhost:5173"
    monkeypatch.delenv("CORS_ORIGINS")
    monkeypatch.setenv("WEB_PORT", "5999")
    assert public_base_url() == "http://localhost:5999"


def test_base_url_ignores_request_headers(monkeypatch):
    from apps.api.src._env import public_base_url

    class Req:
        headers = {"host": "evil.example", "origin": "https://evil.example"}
    monkeypatch.setenv("NOUSVIZ_BASE_URL", "https://app.example.com")
    assert "evil" not in public_base_url(Req())


@pytest.mark.parametrize("sql", [
    "select config from connections",
    "SELECT * FROM public.credentials",
    "select private_key_encrypted from deploy_keys",
    "select token_hash from user_invites",
])
def test_query_blocks_secret_tables(sql):
    from apps.api.src.routes.query import PG_BLOCKED_TABLES
    assert PG_BLOCKED_TABLES.search(sql)


def test_alert_source_rejects_secret_table():
    from apps.api.src.alert_sources import resolve, SourceError
    with pytest.raises(SourceError):
        resolve("pg:connections")
