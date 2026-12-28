"""A database utility's health comes from its saved connection, not
from the plugin's .env-only health script. No database needed."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import query_drivers as qd  # noqa: E402
from apps.api.src.routes import health  # noqa: E402

MYSQL = {"type": "utility", "provides": ["mysql"], "health_check": "scripts/health.sh"}


class _Cur:
    def __init__(self, saved):
        self.saved = saved

    def execute(self, sql, params=None):
        pass

    def fetchone(self):
        return (1,) if self.saved else None


class _Conn:
    def __init__(self, saved):
        self.cur = _Cur(saved)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self):
        return self.cur


class _Driver:
    def __init__(self, fail=None):
        self.fail = fail

    def run(self, sql, params=None, **k):
        if self.fail:
            raise self.fail
        return [{"v": "8.4.8"}]


@pytest.fixture
def plugin(tmp_path):
    (tmp_path / "scripts").mkdir()
    script = tmp_path / "scripts" / "health.sh"
    script.write_text('echo \'{"ok": false, "error": "MySQL not configured (no MYSQL_USER)"}\'; exit 1\n')
    return tmp_path


def _setup(monkeypatch, saved, driver=None):
    monkeypatch.setattr(health, "get_pg_conn", lambda: _Conn(saved))
    monkeypatch.setattr(qd, "get_driver", lambda engine, **k: driver or _Driver())


def test_a_saved_connection_is_checked_instead_of_the_env_script(monkeypatch, plugin):
    _setup(monkeypatch, saved=True)
    assert health.utility_health(plugin, MYSQL) == {"ok": True, "version": "8.4.8"}


def test_a_database_that_is_down_says_so_without_naming_its_host(monkeypatch, plugin):
    err = OSError("(2003, \"Can't connect to MySQL server on 'db.internal.example' (111)\")")
    _setup(monkeypatch, saved=True, driver=_Driver(fail=err))
    out = health.utility_health(plugin, MYSQL)
    assert out["ok"] is False and "can't be reached" in out["error"] and "db.internal" not in out["error"]


def test_a_refused_password_is_reported_as_such(monkeypatch, plugin):
    _setup(monkeypatch, saved=True, driver=_Driver(fail=RuntimeError("(1045, \"Access denied for user 'ro'\")")))
    assert "refused" in health.utility_health(plugin, MYSQL)["error"]


def test_without_a_saved_connection_the_plugin_script_still_decides(monkeypatch, plugin):
    _setup(monkeypatch, saved=False)
    out = health.utility_health(plugin, MYSQL)
    assert out["ok"] is False and "not configured" in out["error"]


def test_a_utility_that_is_not_a_database_and_has_no_script_has_nothing_to_check(monkeypatch, plugin):
    _setup(monkeypatch, saved=True)
    assert health.utility_health(plugin, {"type": "utility", "provides": ["webhooks"]}) is None
