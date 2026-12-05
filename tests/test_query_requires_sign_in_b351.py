"""B351: /api/query requires a signed-in caller for every engine.

Before the fix `/api/query` was in PUBLIC_PREFIXES and anonymous Postgres
queries could read every table declared by any installed plugin.

No live database is touched; the manual checks are in nousviz-docs
1.0/testing/B351-test-plan.md.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import apps.api.src.middleware.auth as auth_mw  # noqa: E402
import apps.api.src.routes.query as query_mod  # noqa: E402
from apps.api.src.routes.query import QueryRequest, execute_query  # noqa: E402


def test_query_is_not_a_public_prefix():
    assert "/api/query" not in auth_mw.PUBLIC_PREFIXES


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_query_route_is_not_public(method):
    assert auth_mw.is_public_route("/api/query", method) is False


def test_auth_contract_does_not_list_query():
    # main._check_auth_contract keeps its own canonical list; re-adding
    # "/api/query" there would silence the tamper warning.
    src = (REPO / "apps" / "api" / "src" / "main.py").read_text()
    block = src[src.index("CANONICAL_PUBLIC_PREFIXES = [") :]
    block = block[: block.index("]")]
    assert '"/api/query"' not in block


def test_anonymous_allowlist_helper_removed():
    assert not hasattr(query_mod, "_get_allowed_tables")


@pytest.mark.parametrize("engine", ["postgres", "clickhouse", "mysql"])
def test_handler_rejects_anonymous_caller(monkeypatch, engine):
    # The handler refuses on its own too, in case the route is ever made
    # public again by hand. Nothing reaches the database.
    monkeypatch.setattr(auth_mw, "get_authenticated_identity", lambda request: None)

    def _no_db():
        raise AssertionError("database must not be touched")

    monkeypatch.setattr(query_mod, "get_pg_conn", _no_db)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            execute_query(
                QueryRequest(sql="SELECT count(*) FROM stripe_customers", db_engine=engine),
                request=None,
            )
        )
    assert exc.value.status_code == 401
