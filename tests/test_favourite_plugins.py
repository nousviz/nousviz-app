"""
/api/favourites/plugins: a user's starred plugins.

Static checks run everywhere. The live-DB round trip is gated behind
NOUSVIZ_RUN_DB_TESTS=1, matching the other migration tests.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

MIGRATIONS = REPO_ROOT / "storage" / "postgres" / "migrations"


def test_migration_is_idempotent_and_has_rollback():
    up = (MIGRATIONS / "084_user_favorite_plugins.sql").read_text()
    down = (MIGRATIONS / "084_user_favorite_plugins_down.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS user_favorite_plugins" in up
    assert "PRIMARY KEY (user_id, plugin_id)" in up
    assert "ON DELETE CASCADE" in up
    # Applied as the postgres superuser, the app's role needs an explicit grant.
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON user_favorite_plugins TO nousviz" in up
    assert "DROP TABLE IF EXISTS user_favorite_plugins" in down


def test_routes_are_registered_with_a_permission():
    from apps.api.src.main import app
    from apps.api.src.rbac.routes import ROUTE_PERMISSIONS

    spec_paths = app.openapi()["paths"]
    paths = {(m.upper(), p) for p, ops in spec_paths.items() for m in ops}
    for key in [
        ("GET", "/api/favourites/plugins"),
        ("PUT", "/api/favourites/plugins/{plugin_id}"),
        ("DELETE", "/api/favourites/plugins/{plugin_id}"),
    ]:
        assert key in paths
        assert ROUTE_PERMISSIONS[key] == "users.read_self"


@pytest.mark.parametrize("bad", ["", "../x", "a b", "a/b", "x" * 101, "-lead", "é"])
def test_plugin_id_validation_rejects_non_slugs(bad):
    from fastapi import HTTPException
    from apps.api.src.routes.favourites import _valid_plugin_id

    with pytest.raises(HTTPException) as exc:
        _valid_plugin_id(bad)
    assert exc.value.status_code == 400


@pytest.mark.parametrize("good", ["statsdrone", "affiliatetrack-scraper", "a_b.c", "P1"])
def test_plugin_id_validation_accepts_slugs(good):
    from apps.api.src.routes.favourites import _valid_plugin_id

    assert _valid_plugin_id(good) == good


@pytest.mark.skipif(
    os.environ.get("NOUSVIZ_RUN_DB_TESTS") != "1",
    reason="live-DB test; set NOUSVIZ_RUN_DB_TESTS=1",
)
def test_add_list_remove_round_trip_is_per_user_and_idempotent():
    import uuid
    from apps.api.src.db import get_pg_conn

    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    with get_pg_conn() as conn:
        cur = conn.cursor()
        for uid in (a, b):
            cur.execute(
                "INSERT INTO users (id, email) VALUES (%s, %s)", (uid, f"{uid}@test.invalid")
            )
        try:
            ins = ("INSERT INTO user_favorite_plugins (user_id, plugin_id) VALUES (%s, %s) "
                   "ON CONFLICT DO NOTHING")
            cur.execute(ins, (a, "p1"))
            cur.execute(ins, (a, "p1"))  # idempotent
            cur.execute(ins, (b, "p2"))
            cur.execute("SELECT plugin_id FROM user_favorite_plugins WHERE user_id = %s", (a,))
            assert [r[0] for r in cur.fetchall()] == ["p1"]
        finally:
            cur.execute("DELETE FROM users WHERE id IN (%s, %s)", (a, b))  # cascades
