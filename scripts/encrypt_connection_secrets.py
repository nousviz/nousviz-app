#!/usr/bin/env python3
"""Encrypt any plaintext connection passwords already stored in connections.config.

Idempotent: rows that are already sealed (or have no password) are skipped.
Run once after upgrading:  .venv/bin/python scripts/encrypt_connection_secrets.py
Requires NOUSVIZ_ENCRYPTION_KEY (loaded from .env if present).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from apps.api.src.connection_secrets import is_sealed, seal_config  # noqa: E402
from apps.api.src.db import get_pg_conn  # noqa: E402


def main() -> int:
    done = skipped = 0
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, config FROM connections")
        for cid, cfg in cur.fetchall():
            if isinstance(cfg, str):
                cfg = json.loads(cfg or "{}")
            pw = (cfg or {}).get("password")
            if not pw or is_sealed(pw):
                skipped += 1
                continue
            cur.execute("UPDATE connections SET config = %s::jsonb WHERE id = %s",
                        (json.dumps(seal_config(cfg)), cid))
            done += 1
    print(f"encrypted {done} connection(s); skipped {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
