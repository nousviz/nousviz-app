"""
Core's semantic index (P233 section G).

Core reads what each installed plugin says about its data through
``nousviz_sdk.semantics.inventory()``, keeps it in memory, and rebuilds it
when one of the plugin's files changes. These tests build a real plugin
layout on disk (the SDK's starter plugin, plus a plugin with no description
files), so the file-change detection runs end to end. No database is used:
"Test now" runs against a stand-in driver.
"""

from __future__ import annotations

import asyncio
import os
import shutil
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sdk"))   # this checkout's SDK, not an older installed one

from apps.api.src import query_drivers, semantic_index  # noqa: E402
from apps.api.src.routes import catalog as catalog_routes  # noqa: E402
from nousviz_sdk import semantics  # noqa: E402

STARTER = REPO_ROOT / "sdk" / "examples" / "starter-plugin"


@pytest.fixture
def layout(tmp_path, monkeypatch):
    """installed/ with the starter plugin and a plugin that describes nothing."""
    installed = tmp_path / "installed"
    community = tmp_path / "community"
    installed.mkdir()
    community.mkdir()
    shutil.copytree(STARTER, installed / "starter-plugin", ignore=shutil.ignore_patterns("__pycache__"))
    bare = installed / "bare"
    bare.mkdir()
    (bare / "plugin.yaml").write_text("name: bare\nversion: 0.1.0\ntype: utility\n")

    from apps.api.src.routes import plugins as plugins_module

    monkeypatch.setattr(plugins_module, "ACTIVE_PLUGIN_DIRS", [installed, community])
    semantic_index.invalidate()
    yield installed
    semantic_index.invalidate()


def _touch_later(path: Path) -> None:
    """Move a file's mtime forward, so the change shows on any filesystem."""
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))


# ── The index ────────────────────────────────────────────────────────


def test_entry_is_the_sdk_inventory(layout):
    entry = semantic_index.get("starter-plugin")
    assert entry["score"]["total"] == 100
    assert entry["scored_with"] == semantics.inventory(layout / "starter-plugin")["scored_with"]
    assert len(entry["questions"]) == 8
    assert {q["verdict"] for q in entry["questions"]} == {"answerable", "partly", "other_data", "planned"}
    assert [m["id"] for m in entry["metrics"]] == ["active_share", "new_items"]
    items = next(d for d in entry["datasets"] if d["name"] == "starter_items")
    assert all(c["description"] for c in items["columns"])
    assert not semantics._schema.check(entry, semantics.schema("inventory"))


def test_plugin_with_no_description_files_scores_zero(layout):
    entry = semantic_index.get("bare")
    assert entry["score"]["total"] == 0
    assert entry["questions"] == [] and entry["metrics"] == [] and entry["datasets"] == []
    assert "error" not in entry
    assert semantic_index.summary("bare")["score"] == 0


def test_plugin_that_is_not_installed_has_no_entry(layout):
    assert semantic_index.get("nope") is None
    assert semantic_index.summary("nope") is None
    assert semantic_index.run_checks("nope") is None


def test_second_read_comes_from_memory(layout):
    semantic_index.get("starter-plugin")
    before = semantic_index.stats()
    again = semantic_index.get("starter-plugin")
    after = semantic_index.stats()
    assert after["builds"] == before["builds"]
    assert after["hits"] == before["hits"] + 1
    assert again is semantic_index.get("starter-plugin")


def test_edited_description_shows_without_a_restart(layout):
    path = layout / "starter-plugin" / "semantics.yaml"
    semantic_index.get("starter-plugin")
    path.write_text(path.read_text().replace("Current status: active, inactive or archived.",
                                             "Where the item is in its life."))
    _touch_later(path)
    items = semantic_index.dataset("starter-plugin", "starter_items")
    status = next(c for c in items["columns"] if c["name"] == "status")
    assert status["description"] == "Where the item is in its life."


def test_new_file_and_new_migration_rebuild_the_entry(layout):
    assert semantic_index.get("bare")["questions"] == []
    (layout / "bare" / "evals").mkdir()
    (layout / "bare" / "evals" / "questions.yaml").write_text(
        "version: 1\nquestions:\n  - id: q1\n    question: How many?\n    verdict: planned\n    missing: the data\n")
    assert [q["id"] for q in semantic_index.get("bare")["questions"]] == ["q1"]

    mig = layout / "bare" / "storage" / "migrations"
    mig.mkdir(parents=True)
    (mig / "001_init.sql").write_text("CREATE TABLE bare_things (id BIGINT, label TEXT);\n")
    (layout / "bare" / "plugin.yaml").write_text(
        "name: bare\nversion: 0.2.0\ndatabases:\n  postgres:\n    tables: [bare_things]\n")
    _touch_later(layout / "bare" / "plugin.yaml")
    entry = semantic_index.get("bare")
    assert entry["plugin"]["version"] == "0.2.0"
    assert [c["name"] for c in entry["datasets"][0]["columns"]] == ["id", "label"]


def test_update_that_replaces_the_folder_is_picked_up(layout):
    """An update swaps the plugin's folder for a new one: new version, new score."""
    assert semantic_index.summary("starter-plugin")["score"] == 100
    old = layout / "starter-plugin"
    shutil.rmtree(old / "evals")
    manifest = old / "plugin.yaml"
    manifest.write_text(manifest.read_text().replace("version: 1.0.0", "version: 1.0.1", 1))
    _touch_later(manifest)
    after = semantic_index.summary("starter-plugin")
    assert after["version"] == "1.0.1"
    assert after["questions"] == 0 and after["score"] < 100


def test_uninstalled_plugin_leaves_the_index(layout):
    assert semantic_index.get("bare") is not None
    shutil.rmtree(layout / "bare")
    assert semantic_index.get("bare") is None
    assert "bare" not in semantic_index._entries


def test_unreadable_plugin_gets_an_empty_entry_not_an_error(layout, monkeypatch):
    def boom(_root):
        raise RuntimeError("broken")

    monkeypatch.setattr(semantics, "inventory", boom)
    entry = semantic_index.get("starter-plugin")
    assert entry["error"] == "RuntimeError" and entry["score"]["total"] == 0
    assert semantic_index.summary("starter-plugin")["score"] == 0


def test_summary_counts(layout):
    s = semantic_index.summary("starter-plugin")
    assert s["id"] == "starter-plugin" and s["display_name"] == "Starter Plugin"
    assert s["tables"] == 3 and s["columns"] == s["columns_described"] > 0
    assert s["metrics"] == 2 and s["questions"] == 8
    assert sum(s["coverage"].values()) == 8
    assert s["areas"]["Tables"] == [35, 35] and s["errors"] == 0


def test_index_keeps_nothing_in_the_database():
    """The plugin's files are the only source: the module has no database access."""
    source = (REPO_ROOT / "apps" / "api" / "src" / "semantic_index.py").read_text()
    assert "get_pg_conn" not in source and "INSERT" not in source and "CREATE TABLE" not in source


def test_describe_table_adds_meaning_and_keeps_live_columns(layout):
    live = {"name": "starter_items", "plugin_id": "starter-plugin", "table_type": "BASE TABLE",
            "row_count_estimate": 3,
            "columns": [{"name": "status", "data_type": "text", "is_nullable": True, "ordinal_position": 4},
                        {"name": "added_by_hand", "data_type": "text", "is_nullable": True, "ordinal_position": 9}]}
    out = semantic_index.describe_table("starter-plugin", live)
    assert out["label"] == "Items" and out["grain"] == "one row per item" and out["description"]
    assert out["columns"][0]["description"].startswith("Current status") and out["columns"][0]["unit"] == "text"
    assert out["columns"][1] == live["columns"][1]            # a column the files don't know is left as it is
    assert "description" not in live["columns"][0]             # the input isn't changed
    assert semantic_index.describe_table("bare", live) is live


# ── Routes ───────────────────────────────────────────────────────────


@pytest.fixture
def as_user(monkeypatch):
    def set_user(role="viewer", allowed=None):
        from apps.api.src.routes import auth

        monkeypatch.setattr(auth, "get_me", lambda request: {"id": "u1", "role": role})
        monkeypatch.setattr(catalog_routes, "user_can_access_plugin",
                            lambda uid, r, slug: allowed is None or slug in allowed)
    return set_user


def test_summary_route_lists_every_installed_plugin(layout, as_user):
    as_user()
    body = asyncio.run(catalog_routes.catalog_summary(request=None, _=None))
    assert [p["id"] for p in body["plugins"]] == ["bare", "starter-plugin"]
    assert [p["score"] for p in body["plugins"]] == [0, 100]
    assert body["scored_with"] == semantics.score(layout / "bare")["scored_with"]


def test_summary_route_hides_plugins_the_user_cannot_access(layout, as_user):
    as_user(allowed={"bare"})
    body = asyncio.run(catalog_routes.catalog_summary(request=None, _=None))
    assert [p["id"] for p in body["plugins"]] == ["bare"]


def test_guide_route_returns_the_entry_or_404(layout):
    from fastapi import HTTPException

    body = asyncio.run(catalog_routes.get_plugin_guide("starter-plugin", request=None, _=None, _gate=None))
    assert body["score"]["total"] == 100 and body["context"]["not_in_this_data"]
    with pytest.raises(HTTPException) as e:
        asyncio.run(catalog_routes.get_plugin_guide("nope", request=None, _=None, _gate=None))
    assert e.value.status_code == 404


def test_new_routes_are_registered_and_gated():
    from apps.api.src.rbac import get_route_permission

    assert get_route_permission("GET", "/api/catalog") == "datasets.read"
    assert get_route_permission("GET", "/api/catalog/plugins/{plugin_id}") == "datasets.read"
    assert get_route_permission("POST", "/api/catalog/plugins/{plugin_id}/test") == "query.run"
    gated = {r.path for r in catalog_routes.router.routes
             if any(getattr(d.call, "__qualname__", "").startswith("requires_plugin_access")
                    for d in r.dependant.dependencies)}
    assert {"/api/catalog/plugins/{plugin_id}", "/api/catalog/plugins/{plugin_id}/test"} <= gated


# ── Test now ─────────────────────────────────────────────────────────


class FakeDriver:
    """Stands in for a query driver: answers from a {table: columns} map
    and records every statement it is asked to run."""

    def __init__(self, tables, failing=()):
        self.tables, self.failing, self.ran = tables, set(failing), []

    def locate(self, name, database=None):
        if name not in self.tables:
            raise query_drivers.QueryError(f"Table '{name}' not found.")
        return query_drivers.TableRef(name=name)

    def columns(self, ref):
        return [query_drivers.ColumnInfo(c, "text", "text") for c in self.tables[ref.name]]

    def run(self, sql, params=None, *, timeout_s=30, max_rows=10_000, sandbox_role=False):
        self.ran.append((sql, sandbox_role))
        return [{"count": 2 if any(f in sql for f in self.failing) else 0}]


def _starter_columns(root: Path) -> dict[str, list[str]]:
    return {t: list(cols) for t, cols in semantics.load(root).created.items()}


def test_test_now_runs_each_data_test_read_only(layout, monkeypatch):
    fake = FakeDriver(_starter_columns(layout / "starter-plugin"))
    monkeypatch.setattr(query_drivers, "get_driver", lambda engine, **kw: fake)
    result = semantic_index.run_checks("starter-plugin")

    assert result["engines"] == {"postgres": "ok"}
    assert result["failed"] == 0 and result["not_run"] == 0 and result["passed"] == len(result["tests"]) >= 3
    assert {t["db"] for t in result["tests"]} == {"postgres"}
    assert all(sql.lstrip().upper().startswith("SELECT COUNT(*)") and sandbox for sql, sandbox in fake.ran)
    assert 'FROM "starter_items"' in " ".join(sql for sql, _ in fake.ran)
    assert result["drift"] == {"undescribed": [], "missing_in_database": [], "missing_tables": []}


def test_test_now_reports_failures_and_drift(layout, monkeypatch):
    cols = _starter_columns(layout / "starter-plugin")
    cols["starter_items"] = [c for c in cols["starter_items"] if c != "status"] + ["added_by_hand"]
    del cols["starter_events"]
    fake = FakeDriver(cols, failing=['"starter_items" GROUP BY'])
    monkeypatch.setattr(query_drivers, "get_driver", lambda engine, **kw: fake)
    result = semantic_index.run_checks("starter-plugin")

    failed = [t for t in result["tests"] if t["passed"] is False]
    assert [(t["table"], t["test"], t["failing_rows"]) for t in failed] == [("starter_items", "unique:name", 2)]
    assert result["drift"]["undescribed"] == ["starter_items.added_by_hand"]
    assert result["drift"]["missing_in_database"] == ["starter_items.status"]
    assert result["drift"]["missing_tables"] == ["starter_events"]


def test_test_now_without_a_connection_reports_why(layout, monkeypatch):
    def no_driver(engine, **kw):
        raise query_drivers.ConnectionMissing("No postgres connection.")

    monkeypatch.setattr(query_drivers, "get_driver", no_driver)
    result = semantic_index.run_checks("starter-plugin")
    assert result["engines"] == {"postgres": "No postgres connection."}
    assert result["passed"] == 0 and result["not_run"] == len(result["tests"]) > 0
    assert all(t["error"] == "No postgres connection." for t in result["tests"])
    assert result["drift"]["missing_tables"] == [] and len(result["not_checked"]) == 3


def test_test_now_never_reads_a_table_the_plugin_does_not_declare(layout, monkeypatch):
    path = layout / "starter-plugin" / "semantics.yaml"
    doc = yaml.safe_load(path.read_text())
    doc["tables"]["users"] = {"db": "postgres", "description": "Not ours.", "tests": {"unique": ["email"]}}
    path.write_text(yaml.safe_dump(doc))
    fake = FakeDriver({**_starter_columns(layout / "starter-plugin"), "users": ["email"]})
    monkeypatch.setattr(query_drivers, "get_driver", lambda engine, **kw: fake)
    result = semantic_index.run_checks("starter-plugin")
    users = [t for t in result["tests"] if t["table"] == "users"]
    assert users and all(t["passed"] is None and "declares" in t["error"] for t in users)
    assert not any("users" in sql for sql, _ in fake.ran)


def test_clickhouse_tables_are_read_from_their_own_database(layout, monkeypatch):
    plugin = layout / "chp"
    (plugin / "storage" / "migrations").mkdir(parents=True)
    (plugin / "storage" / "migrations" / "001.sql").write_text(
        "CREATE TABLE chp_daily (day Date, clicks UInt64) ENGINE = ReplacingMergeTree ORDER BY day;\n")
    (plugin / "plugin.yaml").write_text(
        "name: chp\nversion: 0.1.0\ndatabases:\n  clickhouse:\n    tables: [chp_daily]\n")
    (plugin / "semantics.yaml").write_text(
        "tables:\n  chp_daily:\n    db: clickhouse\n    description: Clicks per day.\n"
        "    columns:\n      day: The day.\n      clicks: Clicks that day.\n"
        "    tests:\n      not_negative: [clicks]\n")

    class FakeClickHouse(FakeDriver):
        def locate(self, name, database=None):
            return query_drivers.TableRef(name=name, database="chp_db", engine_name="ReplacingMergeTree")

    fake = FakeClickHouse({"chp_daily": ["day", "clicks"]})
    seen = []
    monkeypatch.setattr(query_drivers, "get_driver", lambda engine, **kw: seen.append(engine) or fake)
    result = semantic_index.run_checks("chp")
    assert seen == ["clickhouse"] and result["tests"][0]["db"] == "clickhouse"
    assert result["tests"][0]["passed"] is True
    assert "FROM `chp_db`.`chp_daily` FINAL WHERE clicks < 0" in fake.ran[0][0]


# ── The SDK pieces this relies on ────────────────────────────────────


def test_source_files_names_what_load_reads(layout):
    files = {p.relative_to((layout / "starter-plugin").resolve()).as_posix()
             for p in semantics.source_files(layout / "starter-plugin")}
    assert {"plugin.yaml", "semantics.yaml", "metrics.yaml", "insights.yaml", "evals/questions.yaml",
            "storage/migrations"} <= files
    assert any(f.endswith(".sql") for f in files) and not any(f.endswith("_down.sql") for f in files)


def test_data_test_queries_can_read_from_a_qualified_table():
    qs = semantics.datatests.data_test_queries("t", {"unique": ["a"]}, "`db`.`t` FINAL")
    assert qs == [{"test": "unique:a", "table": "t", "error": "",
                   "sql": "SELECT count(*) FROM (SELECT 1 FROM `db`.`t` FINAL GROUP BY a HAVING count(*) > 1) d"}]
    assert semantics.datatests.data_test_queries("bad name", {"unique": ["a"]}, "x")[0]["sql"] == ""
