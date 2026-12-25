"""A database utility's default connection: created on install only when the
manifest's defaults are enough, otherwise from the saved form; the form
shows and edits the connection in use."""
import json

import pytest

from apps.api.src import default_connections as dc
from apps.api.src.connection_secrets import MASK

MYSQL = {
    "type": "utility", "display_name": "MySQL", "provides": ["mysql"],
    "connections": [{"name": "mysql", "env_prefix": "MYSQL_", "fields": [
        {"name": "host", "type": "text", "required": True, "default": "localhost"},
        {"name": "port", "type": "number", "required": False, "default": 3306},
        {"name": "user", "type": "text", "required": True},
        {"name": "password", "type": "password", "required": True},
        {"name": "database", "type": "text", "required": False},
    ]}],
}
CLICKHOUSE = {
    "type": "utility", "display_name": "ClickHouse", "provides": ["clickhouse"],
    "connections": [{"name": "clickhouse", "fields": [
        {"name": "host", "type": "text", "required": True, "default": "localhost"},
        {"name": "port", "type": "number", "required": False, "default": 8123},
        {"name": "user", "type": "text", "required": True, "default": "default"},
        {"name": "password", "type": "password", "required": False},
        {"name": "database", "type": "text", "required": False, "default": "default"},
    ]}],
}


class Cur:
    """The connections table, enough for these queries."""

    def __init__(self, rows=None):
        self.rows = rows or []      # dicts: id, type, config (JSON text), is_default, name
        self._result = []

    def execute(self, sql, params=()):
        if sql.startswith("SELECT id, config FROM connections"):
            hits = [r for r in self.rows if r["type"] == params[0] and r["is_default"]]
            self._result = [(r["id"], r["config"]) for r in hits[:1]]
        elif sql.startswith("INSERT INTO connections"):
            row = {"id": f"c{len(self.rows) + 1}", "name": params[0], "type": params[1],
                   "config": params[2], "is_default": True,
                   "created_by": params[3] if len(params) > 3 else None}
            self.rows.append(row)
            self._result = [(row["id"],)]
        elif sql.startswith("UPDATE connections SET config"):
            for r in self.rows:
                if r["id"] == params[1]:
                    r["config"] = params[0]
            self._result = []
        else:
            raise AssertionError(sql)

    def fetchone(self):
        return self._result[0] if self._result else None


@pytest.fixture(autouse=True)
def fake_seal(monkeypatch):
    """Stand-in encryption, so the tests need no key."""
    from apps.api.src import connection_secrets as cs
    monkeypatch.setattr(cs, "seal", lambda v: v if not v or v == MASK or str(v).startswith("enc:")
                        else "enc:" + v)


def cfg(row):
    return json.loads(row["config"])


def test_only_database_utilities_provide_a_default():
    assert dc.engines_of(MYSQL) == ["mysql"]
    assert dc.engines_of({**MYSQL, "type": "data"}) == []
    assert dc.engines_of({"type": "utility", "provides": ["webhooks"]}) == []


def test_install_creates_no_mysql_connection_without_user_and_password():
    cur = Cur()
    assert dc.create_on_install(cur, MYSQL) == []
    assert cur.rows == []


def test_install_creates_clickhouse_default_from_manifest_defaults():
    cur = Cur()
    assert dc.create_on_install(cur, CLICKHOUSE) == [("clickhouse", "created")]
    (row,) = cur.rows
    assert row["name"] == "ClickHouse (Default)"
    assert cfg(row) == {"host": "localhost", "port": "8123", "user": "default", "database": "default"}


def test_install_keeps_an_existing_default():
    cur = Cur([{"id": "x", "type": "clickhouse", "config": "{}", "is_default": True}])
    assert dc.create_on_install(cur, CLICKHOUSE) == []
    assert len(cur.rows) == 1


def save(cur, values, stored_secret=None, actor_id=None):
    plan = dc.plan_from_form(cur, MYSQL, values, stored_secret=stored_secret)
    if plan["missing"]:
        return plan
    return dc.apply_plan(cur, MYSQL, plan, actor_id=actor_id)


def test_the_plan_writes_nothing():
    cur = Cur()
    plan = dc.plan_from_form(cur, MYSQL, {"host": "db.lan", "user": "ro", "password": "pw"})
    assert plan == {"type": "mysql", "id": None, "missing": [], "used_stored_secret": False,
                    "config": {"host": "db.lan", "user": "ro", "password": "enc:pw"}}
    assert cur.rows == []


def test_saving_the_form_creates_the_default_with_a_sealed_password():
    cur = Cur()
    out = save(cur, {"host": "db.lan", "port": 3306, "user": "ro",
                     "password": "s3cret", "database": "shop"}, actor_id="u1")
    assert out == "c1"
    (row,) = cur.rows
    assert row["name"] == "MySQL (Default)" and row["created_by"] == "u1"
    assert cfg(row) == {"host": "db.lan", "port": "3306", "user": "ro",
                        "password": "enc:s3cret", "database": "shop"}


def test_saving_without_required_fields_creates_nothing():
    cur = Cur()
    out = save(cur, {"host": "localhost", "port": 3306, "user": "", "password": ""})
    assert out["missing"] == ["user", "password"]
    assert cur.rows == []


def test_saving_fixes_the_broken_default_older_installs_left():
    broken = {"id": "old", "type": "mysql", "is_default": True,
              "config": json.dumps({"host": "localhost", "port": "3306"})}
    cur = Cur([broken])
    out = save(cur, {"host": "127.0.0.1", "port": 3307, "user": "ro", "password": "pw", "database": ""})
    assert out == "old" and len(cur.rows) == 1
    assert cfg(broken) == {"host": "127.0.0.1", "port": "3307", "user": "ro", "password": "enc:pw"}


def test_a_masked_password_keeps_the_one_in_use():
    row = {"id": "c", "type": "mysql", "is_default": True,
           "config": json.dumps({"host": "a", "user": "ro", "password": "enc:old"})}
    cur = Cur([row])
    save(cur, {"host": "b", "user": "ro", "password": MASK},
         stored_secret=lambda: pytest.fail("not needed"))
    assert cfg(row) == {"host": "b", "user": "ro", "password": "enc:old"}


def test_a_masked_password_falls_back_to_the_saved_credential():
    cur = Cur()
    plan = dc.plan_from_form(cur, MYSQL, {"host": "a", "user": "ro", "password": MASK},
                             stored_secret=lambda: "from-vault")
    assert plan["used_stored_secret"] is True
    dc.apply_plan(cur, MYSQL, plan)
    assert cfg(cur.rows[0])["password"] == "enc:from-vault"


def test_the_form_shows_the_connection_in_use_with_the_password_masked():
    cur = Cur([{"id": "c", "type": "mysql", "is_default": True,
                "config": json.dumps({"host": "127.0.0.1", "port": "3307", "user": "ro",
                                      "password": "enc:x", "database": "shop"})}])
    assert dc.form_values(cur, MYSQL) == {"host": "127.0.0.1", "port": "3307", "user": "ro",
                                          "password": MASK, "database": "shop"}
    assert dc.form_values(Cur(), MYSQL) is None


# ── Install options and what the install hook set up ─────────────────────

BUNDLED_CH = {**CLICKHOUSE, "connections": [{**CLICKHOUSE["connections"][0], "env_prefix": "CLICKHOUSE_"}],
              "install_modes": [{"value": "bundled", "label": "On this server"},
                                {"value": "external", "label": "Existing", "run_install_hook": False}]}


def test_install_mode_defaults_to_the_first_and_refuses_unknown_ones():
    assert dc.pick_install_mode(BUNDLED_CH, None)["value"] == "bundled"
    assert dc.pick_install_mode(BUNDLED_CH, "external")["run_install_hook"] is False
    with pytest.raises(ValueError, match="bundled, external"):
        dc.pick_install_mode(BUNDLED_CH, "cloud")
    assert dc.pick_install_mode(MYSQL, None) is None
    with pytest.raises(ValueError):
        dc.pick_install_mode(MYSQL, "bundled")


def test_hook_values_come_from_the_env_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text("POSTGRES_DB=x\nCLICKHOUSE_HOST=127.0.0.1\nCLICKHOUSE_PORT=8123\n"
                   "CLICKHOUSE_USER=default\nCLICKHOUSE_PASSWORD=abc123\nCLICKHOUSE_DATABASE=nousviz\n")
    assert dc.hook_values(BUNDLED_CH, env) == {"host": "127.0.0.1", "port": "8123", "user": "default",
                                               "password": "abc123", "database": "nousviz"}
    assert dc.hook_values(BUNDLED_CH, tmp_path / "missing") == {}
    assert dc.hook_values(CLICKHOUSE, env) == {}          # no env_prefix declared


def test_bundled_install_creates_the_connection_with_the_generated_password():
    cur = Cur()
    hook = {"host": "127.0.0.1", "port": "8123", "user": "default", "password": "abc123", "database": "nousviz"}
    assert dc.create_on_install(cur, BUNDLED_CH, hook) == [("clickhouse", "created")]
    assert cfg(cur.rows[0]) == {**hook, "password": "enc:abc123"}


def test_reinstall_repairs_a_passwordless_default_for_the_same_server():
    old = {"id": "ch", "type": "clickhouse", "is_default": True,
           "config": json.dumps({"host": "localhost", "port": "8123", "user": "default", "database": "default"})}
    cur = Cur([old])
    hook = {"host": "127.0.0.1", "port": "8123", "user": "default", "password": "abc123", "database": "nousviz"}
    assert dc.create_on_install(cur, BUNDLED_CH, hook) == [("clickhouse", "repaired")]
    assert cfg(old)["password"] == "enc:abc123" and len(cur.rows) == 1


def test_reinstall_leaves_another_server_and_a_set_password_alone():
    other = {"id": "a", "type": "clickhouse", "is_default": True,
             "config": json.dumps({"host": "ch.lan", "port": "8123", "user": "u"})}
    hook = {"host": "127.0.0.1", "port": "8123", "user": "default", "password": "abc123"}
    assert dc.create_on_install(Cur([other]), BUNDLED_CH, hook) == []
    assert "password" not in cfg(other)
    has_pw = {"id": "b", "type": "clickhouse", "is_default": True,
              "config": json.dumps({"host": "127.0.0.1", "port": "8123", "password": "enc:keep"})}
    assert dc.create_on_install(Cur([has_pw]), BUNDLED_CH, hook) == []
    assert cfg(has_pw)["password"] == "enc:keep"
