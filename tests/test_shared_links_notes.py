"""
The share routes use `shared_links.notes`, so a migration must create it.

Before migration 083, `GET /api/shares` selected `notes` from a table that
never had the column and returned a 500 on every fresh install.

Live-DB test is gated behind NOUSVIZ_RUN_DB_TESTS=1, matching the other
migration tests.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

MIGRATIONS = REPO_ROOT / "storage" / "postgres" / "migrations"


def _forward_migrations_sql() -> str:
    files = sorted(p for p in MIGRATIONS.glob("[0-9]*.sql") if not p.name.endswith("_down.sql"))
    return "\n".join(p.read_text() for p in files)


def test_share_route_columns_exist_in_migrations():
    """Every shared_links column the share routes touch is created by a
    forward migration."""
    sql = _forward_migrations_sql()
    # `notes` is selected by list_shares and written by update_share.
    created_in_table = re.search(
        r"CREATE TABLE IF NOT EXISTS shared_links \((.*?)\);", sql, re.DOTALL
    )
    assert created_in_table, "shared_links CREATE TABLE not found"
    added_later = re.search(
        r"ALTER TABLE shared_links\s+ADD COLUMN IF NOT EXISTS notes\b", sql
    )
    assert re.search(r"\bnotes\b", created_in_table.group(1)) or added_later, (
        "shared_links.notes is read by /api/shares but no migration creates it"
    )


def test_notes_migration_is_idempotent_and_has_rollback():
    up = (MIGRATIONS / "083_shared_links_notes.sql").read_text()
    down = (MIGRATIONS / "083_shared_links_notes_down.sql").read_text()
    assert "ADD COLUMN IF NOT EXISTS notes" in up
    assert "DROP COLUMN IF EXISTS notes" in down


@pytest.mark.skipif(
    os.environ.get("NOUSVIZ_RUN_DB_TESTS") != "1",
    reason="live-DB test; set NOUSVIZ_RUN_DB_TESTS=1",
)
def test_list_shares_query_runs_against_live_schema():
    from apps.api.src.db import get_pg_conn

    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT share_id, title, page_path, resource_type, notes,
                   password_hash IS NOT NULL as has_password,
                   created_at, expires_at, access_count, last_accessed, revoked,
                   expires_at < now() as expired
            FROM shared_links ORDER BY created_at DESC LIMIT 1
            """
        )
        cur.fetchall()
