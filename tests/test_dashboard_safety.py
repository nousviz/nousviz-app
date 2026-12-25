"""Dashboards in the web app: deleting drops the dashboard's grants, and
every rate limit reads the address nginx saw. No database: connections
are faked."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.routes import dashboards as mod  # noqa: E402


class _Db:
    """Answers each statement from `answers` in turn; records them all."""
    def __init__(self, *answers):
        self.answers, self.all = list(answers), []

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def cursor(self): return self

    def execute(self, sql, params=None):
        self.all.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.answers.pop(0) if self.answers else None


def test_deleting_a_dashboard_drops_its_grants(monkeypatch):
    db = _Db(("old",))
    monkeypatch.setattr(mod, "get_pg_conn", lambda: db)
    assert mod.delete_dashboard("old", SimpleNamespace(), None) == {"deleted": True}
    assert db.all[1] == ("DELETE FROM resource_acls WHERE resource_type = 'dashboard' AND resource_id = %s", ("old",))



def test_no_rate_limit_or_log_trusts_the_first_forwarded_address():
    """The first X-Forwarded-For entry is whatever the client wrote: keying
    a limit on it let anyone skip it with a new value per request."""
    first_entry = re.compile(r"""forwarded-for["'][^\n]*\n?[^\n]*split\(["'],["']\)\[0\]""", re.I)
    for path in (REPO / "apps/api/src").rglob("*.py"):
        assert not first_entry.search(path.read_text()), path
    for name in ("auth", "share", "health", "plugins", "activity"):
        assert "_client_ip(request)" in (REPO / f"apps/api/src/routes/{name}.py").read_text()


def test_the_address_is_the_one_nginx_saw():
    from apps.api.src.request_ip import client_ip

    def req(peer, **headers):
        return SimpleNamespace(client=SimpleNamespace(host=peer),
                               headers={k.replace("_", "-"): v for k, v in headers.items()})
    assert client_ip(req("127.0.0.1", x_forwarded_for="6.6.6.6, 203.0.113.9")) == "203.0.113.9"
    assert client_ip(req("198.51.100.7", x_forwarded_for="6.6.6.6")) == "198.51.100.7"
