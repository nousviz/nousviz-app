"""P233: nousviz_sdk.semantics — file formats, checks, score, inventory, drift,
data tests and sample values. Everything runs on a made-up plugin written to
a temp folder; the database helpers run on an in-memory SQLite database."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "sdk"))

from nousviz_sdk import semantics, testing  # noqa: E402
from nousviz_sdk.semantics import __main__ as cli  # noqa: E402
from nousviz_sdk.semantics import _schema, comments  # noqa: E402

MIGRATION = """
CREATE TABLE IF NOT EXISTS shop_daily_sales (
    day          DATE NOT NULL,
    country      TEXT NOT NULL,
    channel      TEXT,
    customer_ref TEXT,
    orders       INTEGER NOT NULL DEFAULT 0,
    revenue      NUMERIC(14,2) NOT NULL DEFAULT 0,
    product_rev  NUMERIC(14,2),
    shipping_rev NUMERIC(14,2),
    PRIMARY KEY (day, country, channel)
);
CREATE TABLE shop_state (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""

MANIFEST = {
    "name": "shop-example", "version": "0.1.0", "display_name": "Shop example",
    "databases": {"postgres": {"tables": ["shop_daily_sales", "shop_state"]}},
    "datasets": [
        {"name": "shop_daily_sales", "label": "Daily sales", "semantic_type": "fact", "db": "postgres",
         "grain": "one row per day, country and channel",
         "description": "Orders and revenue per day.\n\nSum revenue only within one currency.",
         "freshness": {"updates": "daily", "lag": "1d", "partial_latest": "month"}},
        {"name": "shop_state", "label": "State", "semantic_type": "operational", "db": "postgres",
         "description": "Sync bookkeeping."},
    ],
}

SEMANTICS = {
    "version": 1, "purpose": "Sales of a made-up shop.",
    "tables": {
        "shop_daily_sales": {
            "db": "postgres", "label": "Daily sales", "semantic_type": "fact",
            "description": "Orders and revenue per day.", "grain": "one row per day, country and channel",
            "columns": {
                "day": {"description": "Sales day.", "unit": "date", "dimension": "date"},
                "country": {"description": "ISO country code of the order.", "unit": "text",
                            "dimension": "country_iso2"},
                "channel": {"description": "Where the order came from.", "unit": "text"},
                "customer_ref": {"description": "The shop's customer reference.", "unit": "text", "sensitive": True},
                "orders": {"description": "Orders placed.", "unit": "count"},
                "revenue": {"description": "Order value.", "unit": "money_native"},
                "product_rev": {"description": "Value of products.", "unit": "money_native"},
                "shipping_rev": {"description": "Value of shipping.", "unit": "money_native"},
            },
            "tests": {"not_negative": ["orders"], "unique": ["day", "country", "channel"],
                      "sum_equals": {"total": "revenue", "parts": ["product_rev", "shipping_rev"]},
                      "between": {"orders": [0, 100000]}},
        },
        "shop_state": {"db": "postgres", "label": "State", "semantic_type": "operational",
                       "description": "Sync bookkeeping.",
                       "columns": {"key": "State key.", "value": "Its value."}},
    },
    "entities": {"order": "One purchase."}, "rules": {"currency": "One currency per shop."},
    "glossary": {"AOV": "Average order value."}, "sensitive": {"personal": ["customer_ref"]},
    "not_in_this_data": ["Refunds."],
}

METRICS = {"version": 1, "metrics": [
    {"id": "aov", "label": "Average order value", "description": "Revenue per order.",
     "sql": "SUM(revenue)::float / NULLIF(SUM(orders), 0)", "table": "shop_daily_sales", "db": "postgres",
     "grain": ["country"], "unit": "money_native", "certified": True},
]}

INSIGHTS = {"queries": [{"id": "days", "label": "Days with sales", "fallback_empty": True,
                         "sql": "SELECT count(*) FROM shop_daily_sales"}]}


def _question(i: int, **extra) -> dict:
    q = {"id": f"q-{i:02d}", "question": f"Made-up question {i}?", "verdict": "answerable",
         "data": ["shop_daily_sales.revenue", "orders"]}
    q.update(extra)
    return q


def make_plugin(root: Path, *, questions: list | None = None, semantics_doc: dict | None = SEMANTICS,
                metrics_doc: dict | None = METRICS, manifest: dict | None = None, migration: str = MIGRATION,
                insights: dict | None = INSIGHTS) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "plugin.yaml").write_text(yaml.safe_dump(manifest or MANIFEST, sort_keys=False))
    (root / "storage" / "migrations").mkdir(parents=True, exist_ok=True)
    (root / "storage" / "migrations" / "001_init.sql").write_text(migration)
    (root / "storage" / "migrations" / "001_init_down.sql").write_text("DROP TABLE shop_daily_sales;")
    if semantics_doc is not None:
        (root / "semantics.yaml").write_text(yaml.safe_dump(semantics_doc, sort_keys=False))
    if metrics_doc is not None:
        (root / "metrics.yaml").write_text(yaml.safe_dump(metrics_doc, sort_keys=False))
    if insights is not None:
        (root / "insights.yaml").write_text(yaml.safe_dump(insights, sort_keys=False))
    if questions is not None:
        (root / "evals").mkdir(exist_ok=True)
        (root / "evals" / "questions.yaml").write_text(yaml.safe_dump({"version": 1, "questions": questions}))
    return root


def errors(root: Path) -> list[dict]:
    return [p for p in semantics.validate(root) if p["level"] == "error"]


def points_for_testing(root: Path) -> float:
    return semantics.score(root)["areas"]["Testing"][0]


EIGHT = [_question(i, key_points=["names the country"]) for i in range(1, 9)]


# ── Schemas and validation ──────────────────────────────────────────────────

def test_every_schema_loads_and_names_itself():
    for name in semantics.SCHEMA_NAMES:
        sch = semantics.schema(name)
        assert sch["$id"].endswith(f"{name}.schema.json") and sch["title"]


def test_a_complete_plugin_has_no_problems(tmp_path):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    assert semantics.validate(root) == []
    assert semantics.score(root)["total"] == 100


def test_a_question_naming_a_missing_column_fails_with_its_id_and_the_column(tmp_path):
    root = make_plugin(tmp_path / "p", questions=[_question(1, data=["shop_daily_sales.refunds"])])
    (problem,) = errors(root)
    assert "q-01" in problem["path"] and "refunds" in problem["message"] and problem["fix"]
    with pytest.raises(AssertionError, match="refunds"):
        testing.assert_questions_valid(root)


def test_partly_without_missing_fails_naming_the_id(tmp_path):
    root = make_plugin(tmp_path / "p", questions=[_question(3, verdict="partly")])
    (problem,) = errors(root)
    assert problem["path"] == "questions[q-03].missing"


def test_a_question_needs_only_id_question_verdict_and_data(tmp_path):
    root = make_plugin(tmp_path / "p", questions=[_question(1)])
    assert errors(root) == []
    testing.assert_questions_valid(root)


def test_data_shorthand_wildcards_tables_and_planned_questions(tmp_path):
    qs = [_question(1, data=["shop_daily_sales.day", "country", "shop_state"]),
          _question(2, data=["shop_daily_sales.product_*"]),
          _question(3, verdict="planned", data=["shop_refunds.amount"]),          # not built yet: allowed
          _question(4, verdict="other_data", data=[], missing="Refund data."),
          _question(5, audience=["owner", "support"])]
    root = make_plugin(tmp_path / "p", questions=qs)
    assert errors(root) == []
    bad = make_plugin(tmp_path / "bad", questions=[_question(1, data=["nowhere.x"]), _question(1),
                                                   _question(2, verdict="maybe"), _question(4, data=[])])
    messages = " | ".join(p["message"] for p in errors(bad))
    assert "no table 'nowhere'" in messages and "used twice" in messages
    assert "must be one of answerable" in messages and "needs at least one `data` entry" in messages


def test_unknown_question_metric_and_unknown_field_are_errors(tmp_path):
    root = make_plugin(tmp_path / "p", questions=[_question(1, metric="aov"), _question(2, metric=["nope"]),
                                                  _question(3, expected_answer="42")])
    messages = " | ".join(p["message"] for p in errors(root))
    assert "no metric 'nope'" in messages and "not a known field" in messages and "'aov'" not in messages


def test_metric_sql_naming_a_missing_column_fails(tmp_path):
    doc = {"version": 1, "metrics": [dict(METRICS["metrics"][0], sql="SUM(revenu) / NULLIF(SUM(orders), 0)")]}
    root = make_plugin(tmp_path / "p", metrics_doc=doc, questions=EIGHT)
    (problem,) = errors(root)
    assert problem["file"] == "metrics.yaml" and "'revenu'" in problem["message"]
    with pytest.raises(AssertionError):
        testing.assert_metrics_valid(root)


def test_sql_identifiers_skip_functions_casts_strings_and_keywords():
    from nousviz_sdk.semantics._validate import sql_identifiers

    sql = "SUM(CASE WHEN channel = 'web and app' THEN revenue ELSE 0 END)::float / NULLIF(count(DISTINCT day), 0)"
    # `day` is also a SQL word (interval units), so it is left unchecked rather than risk a false error
    assert sql_identifiers(sql) == ["channel", "revenue"]
    assert sql_identifiers("CAST(orders AS Float64) * 100") == ["orders"]


def test_metrics_only_in_semantics_yaml_still_work_with_a_deprecation_warning(tmp_path):
    sem = dict(SEMANTICS, metrics={"aov": {"label": "AOV", "definition": "Revenue per order.",
                                           "source": "calculation", "formula": "sum(revenue) / sum(orders)"}})
    root = make_plugin(tmp_path / "p", semantics_doc=sem, metrics_doc=None, questions=EIGHT)
    problems = semantics.validate(root)
    assert [p["level"] for p in problems] == ["warning"] and "deprecated" in problems[0]["message"]
    assert semantics.score(root)["areas"]["Metrics"] == [15, 15]
    assert semantics.inventory(root)["metrics"][0]["source"] == "semantics.yaml"


def test_dimensions_shared_prefixed_and_unknown(tmp_path):
    sem = json.loads(json.dumps(SEMANTICS))
    sem["tables"]["shop_daily_sales"]["columns"]["channel"]["dimension"] = "shop-example:channel"
    assert errors(make_plugin(tmp_path / "ok", semantics_doc=sem, questions=EIGHT)) == []
    sem["tables"]["shop_daily_sales"]["columns"]["channel"]["dimension"] = "sales_channel"
    (problem,) = errors(make_plugin(tmp_path / "bad", semantics_doc=sem, questions=EIGHT))
    assert "unknown dimension 'sales_channel'" in problem["message"] and "shop-example:" in problem["fix"]


def test_broken_yaml_and_bad_freshness_are_reported_not_raised(tmp_path):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    (root / "semantics.yaml").write_text("tables: [unclosed")
    man = json.loads(json.dumps(MANIFEST))
    man["datasets"][0]["freshness"] = {"partial_latest": "week", "lag": "soon"}
    (root / "plugin.yaml").write_text(yaml.safe_dump(man))
    messages = " | ".join(f"{p['file']}: {p['message']}" for p in errors(root))
    assert "semantics.yaml: does not parse" in messages
    assert "must be one of day, month, none" in messages and "'soon' does not match" in messages


# ── The ai: block ───────────────────────────────────────────────────────────

def _ai_problems(root: Path, ai) -> list[tuple[str, str, str]]:
    make_plugin(root, questions=EIGHT, manifest={**MANIFEST, "ai": ai})
    return [(p["level"], p["path"], p["message"]) for p in semantics.validate(root)]


@pytest.mark.parametrize("ai", [
    None, {}, {"allowed": False}, {"allowed": True}, {"exclude_tables": None},
    {"allowed": True, "exclude_tables": ["shop_state"], "exclude_columns": {"shop_daily_sales": ["customer_ref"]}},
])
def test_a_correct_ai_block_has_no_problems(tmp_path, ai):
    assert _ai_problems(tmp_path / "p", ai) == []


@pytest.mark.parametrize("ai", [
    "yes", [], {"allowed": "no"}, {"allowed": None}, {"exclude_tables": "shop_state"}, {"exclude_tables": [""]},
    {"exclude_colums": {}}, {"exclude_columns": ["customer_ref"]},
    {"exclude_columns": {"shop_daily_sales": "customer_ref"}}, {"exclude_columns": {"shop_daily_sales": None}},
])
def test_an_ai_block_nousviz_would_refuse_is_an_error(tmp_path, ai):
    """The SDK and core read the block separately: they must agree on what is wrong."""
    sys.path.insert(0, str(REPO_ROOT))
    from apps.api.src.ai.policy import parse_ai_block
    assert parse_ai_block(ai).error
    problems = _ai_problems(tmp_path / "p", ai)
    assert "error" in {level for level, _, _ in problems}
    assert all(path.startswith("ai") for _, path, _ in problems)


def test_misspelled_names_in_the_ai_block_are_reported(tmp_path):
    root = tmp_path / "p"
    assert _ai_problems(root, {"allowed": True, "exclude_tables": ["shop_stat"], "exclude_columns": {"shop_sales": ["x"]}}) == [
        ("error", "ai.exclude_tables", "no Postgres table 'shop_stat', so this hides nothing"),
        ("error", "ai.exclude_columns", "no Postgres table 'shop_sales', so this hides nothing")]
    with pytest.raises(AssertionError, match="shop_stat"):
        testing.assert_semantics_complete(root)
    assert _ai_problems(root, {"allowed": True, "exclude_columns": {"shop_daily_sales": ["customer_reff", "customer_*", "country"]}}) == [
        ("warning", "ai.exclude_columns.shop_daily_sales",
         f"no migration creates shop_daily_sales.{name}, so this hides nothing")
        for name in ("customer_reff", "customer_*")]


def test_an_ai_block_with_lists_but_without_allowed_is_reported(tmp_path):
    assert _ai_problems(tmp_path / "p", {"exclude_tables": ["shop_state"]}) == [
        ("warning", "ai.allowed", "not set, so AI can read nothing of this plugin")]


def test_an_ai_block_cannot_hide_a_clickhouse_table(tmp_path):
    manifest = {**MANIFEST, "databases": {**MANIFEST["databases"], "clickhouse": {"tables": ["shop_clicks"]}},
                "ai": {"allowed": True, "exclude_tables": ["shop_clicks"]}}
    root = make_plugin(tmp_path / "p", questions=EIGHT, manifest=manifest)
    assert [p["path"] for p in errors(root)] == ["ai.exclude_tables"]


# ── Score ───────────────────────────────────────────────────────────────────

def test_questions_area_five_for_eight_valid_five_more_for_key_points(tmp_path):
    plain = [_question(i) for i in range(1, 9)]
    assert points_for_testing(make_plugin(tmp_path / "a", questions=plain)) == 10          # 5 insights + 5
    assert points_for_testing(make_plugin(tmp_path / "b", questions=EIGHT)) == 15
    assert points_for_testing(make_plugin(tmp_path / "c", questions=EIGHT[:4])) == 10      # 5 + 2.5 + 2.5
    assert points_for_testing(make_plugin(tmp_path / "d", questions=None)) == 5


def test_planned_questions_count_toward_eight_but_not_toward_key_points(tmp_path):
    qs = EIGHT[:4] + [_question(i, verdict="planned", data=["later.x"]) for i in range(5, 9)]
    assert points_for_testing(make_plugin(tmp_path / "a", questions=qs)) == 15
    planned_only = [_question(i, verdict="planned", data=[]) for i in range(1, 9)]
    assert points_for_testing(make_plugin(tmp_path / "b", questions=planned_only)) == 10


def test_a_question_with_errors_does_not_count(tmp_path):
    qs = EIGHT[:7] + [_question(8, data=["shop_daily_sales.nope"], key_points=["x"])]
    r = semantics.score(make_plugin(tmp_path / "p", questions=qs))
    item = next(i for i in r["items"] if "valid golden questions" in i["why"])
    assert item["got"] < 5 and "1 with errors" in item["why"]


def test_cli_score_json_min_and_check(tmp_path, capsys):
    root = make_plugin(tmp_path / "p", questions=EIGHT[:2])
    assert cli.main(["score", str(root), "--json"]) == 0
    total = json.loads(capsys.readouterr().out)["total"]
    assert cli.main(["score", str(root)]) == 0
    assert f"Semantic score: {total}/100" in capsys.readouterr().out
    assert cli.main(["score", str(root), "--min", str(total + 1)]) == 1
    assert cli.main(["score", str(root), "--min", str(total)]) == 0
    capsys.readouterr()
    assert cli.main(["check", str(root)]) == 0 and "0 error(s)" in capsys.readouterr().out
    assert cli.main(["check", str(tmp_path / "nothing-here")]) == 2


# ── Completeness, gaps, drift ───────────────────────────────────────────────

def test_an_undescribed_new_column_fails_the_test_and_shows_in_gaps_and_drift(tmp_path):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    testing.assert_semantics_complete(root)
    testing.assert_no_stale_descriptions(root)
    testing.assert_insights_safe(root)
    (root / "storage" / "migrations" / "002_coupon.sql").write_text(
        "ALTER TABLE shop_daily_sales ADD COLUMN IF NOT EXISTS coupon_code TEXT;")
    with pytest.raises(AssertionError, match="shop_daily_sales.coupon_code"):
        testing.assert_semantics_complete(root)
    assert any(g["todo"] == "describe shop_daily_sales.coupon_code" for g in semantics.gaps(root))
    live = {"shop_daily_sales": ["day", "country", "coupon_code", "added_by_hand"], "stray_table": ["x"]}
    d = semantics.drift(root, live)
    assert d["undescribed"] == ["shop_daily_sales.coupon_code", "shop_daily_sales.added_by_hand"]
    assert "shop_daily_sales.orders" in d["missing_in_database"]
    assert d["undeclared_tables"] == ["stray_table"] and d["missing_tables"] == ["shop_state"]


def test_a_described_column_that_no_migration_creates_is_stale(tmp_path):
    sem = json.loads(json.dumps(SEMANTICS))
    sem["tables"]["shop_daily_sales"]["columns"]["old_col"] = "Gone."
    root = make_plugin(tmp_path / "p", semantics_doc=sem, questions=EIGHT)
    with pytest.raises(AssertionError, match="old_col"):
        testing.assert_no_stale_descriptions(root)


def test_columns_named_key_or_index_are_columns_and_constraint_lines_are_not(tmp_path):
    root = make_plugin(tmp_path / "p", migration=MIGRATION + """
        CREATE TABLE shop_misc (`index` INT, key TEXT, UNIQUE (key), INDEX idx key TYPE minmax,
            CONSTRAINT c CHECK (key <> ''));""")
    assert semantics.created_columns(root)["shop_state"] == ["key", "value"]
    assert semantics.created_columns(root)["shop_daily_sales"][-1] == "shipping_rev"


# ── Inventory ───────────────────────────────────────────────────────────────

def test_inventory_matches_its_schema_and_carries_everything(tmp_path):
    root = make_plugin(tmp_path / "p", questions=EIGHT[:6] + [
        _question(7, verdict="partly", missing="Refunds."), _question(8, verdict="planned", data=[])])
    inv = semantics.inventory(root)
    assert _schema.check(inv, semantics.schema("inventory")) == []
    json.dumps(inv)
    sales = inv["datasets"][0]
    assert sales["freshness_note"] == "updates daily; data may arrive up to 1d late; this month is partial"
    cols = {c["name"]: c for c in sales["columns"]}
    assert cols["country"]["dimension"] == "country_iso2" and cols["customer_ref"]["sensitive"] is True
    assert inv["coverage"] == {"answerable": 6, "partly": 1, "planned": 1}
    assert inv["questions"][0]["data"] == ["shop_daily_sales.revenue", "shop_daily_sales.orders"]
    assert inv["metrics"][0]["certified"] is True and inv["metrics"][0]["sql"]
    assert inv["score"]["total"] == semantics.score(root)["total"] and inv["scored_with"]
    assert inv["tier"] is None and inv["plugin"]["display_name"] == "Shop example"


# ── A plugin with none of the files ─────────────────────────────────────────

def test_a_plugin_without_the_files_warns_and_scores_zero_areas(tmp_path):
    man = {"name": "bare", "version": "1.0.0", "databases": {"postgres": {"tables": ["shop_daily_sales"]}}}
    root = make_plugin(tmp_path / "p", manifest=man, semantics_doc=None, metrics_doc=None, insights=None)
    problems = semantics.validate(root)
    assert problems and all(p["level"] == "warning" for p in problems)
    r = semantics.score(root)
    assert r["total"] == 0 and all(got == 0 for got, _ in r["areas"].values())
    assert _schema.check(semantics.inventory(root), semantics.schema("inventory")) == []
    assert cli.main(["check", str(root)]) == 0 and cli.main(["check", str(root), "--strict"]) == 1


def test_the_file_functions_open_no_database_or_network(tmp_path, monkeypatch):
    import socket

    root = make_plugin(tmp_path / "p", questions=EIGHT)

    def refuse(*a, **k):
        raise AssertionError("a semantics function opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    assert semantics.score(root)["total"] == 100 and semantics.validate(root) == []
    assert semantics.inventory(root)["datasets"] and semantics.gaps(root) == []


# ── Data tests and sample values (on SQLite) ────────────────────────────────

@pytest.fixture()
def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE shop_daily_sales (day TEXT, country TEXT, channel TEXT, customer_ref TEXT, orders INT,
                                       revenue REAL, product_rev REAL, shipping_rev REAL);
        CREATE TABLE shop_state (key TEXT, value TEXT);
        INSERT INTO shop_daily_sales VALUES ('2030-01-01', 'GB', 'web', 'c-1', 3, 30, 25, 5),
                                            ('2030-01-01', 'DE', 'app', 'c-2', 2, 20, 18, 2),
                                            ('2030-01-02', 'GB', 'web', 'c-3', 1, 10, 9, 1);
    """)
    for i in range(30):
        conn.execute("INSERT INTO shop_state VALUES (?, ?)", (f"k{i}", f"v{i}"))
    yield conn
    conn.close()


def run_on(conn):
    return lambda sql: conn.execute(sql).fetchall()


def test_data_tests_pass_on_good_data_and_report_bad_data_without_raising(tmp_path, db):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    results = semantics.run_data_tests(root, run_on(db))
    assert len(results) == 4 and all(r["passed"] for r in results)
    db.execute("INSERT INTO shop_daily_sales VALUES ('2030-01-03', 'GB', 'web', 'c-4', -1, 10, 3, 1)")
    by_test = {r["test"]: r for r in semantics.run_data_tests(root, run_on(db))}
    assert by_test["not_negative:orders"]["passed"] is False and by_test["not_negative:orders"]["failing_rows"] == 1
    assert by_test["sum_equals:revenue"]["passed"] is False
    assert by_test["unique:day,country,channel"]["passed"] is True


def test_a_data_test_that_cannot_run_reports_its_error(tmp_path, db):
    root = make_plugin(tmp_path / "p", questions=EIGHT)

    def broken(sql):
        raise RuntimeError("connection lost")

    results = semantics.run_data_tests(root, broken)
    assert all(r["passed"] is None and r["error"] == "RuntimeError" for r in results)
    unsafe = semantics.datatests.data_test_queries("shop; DROP TABLE x", {"not_negative": ["orders"]})
    assert unsafe[0]["sql"] == "" and unsafe[0]["error"]
    assert semantics.validate(make_plugin(tmp_path / "q", questions=EIGHT, semantics_doc={
        "tables": {"shop_state": {"description": "State.", "tests": {"not_negative": ["nope"]},
                                  "columns": {"key": "k", "value": "v"}}}}))[0]["message"].endswith("'nope'")


def test_sample_values_are_few_skip_sensitive_and_write_nothing(tmp_path, db):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    samples = semantics.collect_sample_values(root, run_on(db))
    assert samples["shop_daily_sales"]["country"] == ["GB", "DE"]
    assert samples["shop_daily_sales"]["channel"] == ["web", "app"]
    assert "customer_ref" not in samples["shop_daily_sales"]      # sensitive
    assert "day" not in samples["shop_daily_sales"]               # a date, not text
    assert "shop_state" not in samples                            # 30 distinct keys: not categorical
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


def test_run_insights_reports_a_failing_query_and_runs_the_rest(tmp_path, db):
    ins = {"queries": [{"id": "bad", "sql": "SELECT * FROM missing_table", "fallback_empty": True}] + INSIGHTS["queries"]}
    root = make_plugin(tmp_path / "p", insights=ins, questions=EIGHT)
    bad, good = semantics.run_insights(root, run_on(db))
    assert bad["error"] == "OperationalError" and good["rows"] == [(3,)]


# ── Comments and the generated datasets: block ──────────────────────────────

def test_postgres_comments_and_generated_datasets(tmp_path, capsys):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    sql = comments.postgres_comments_sql(root)
    assert "COMMENT ON TABLE shop_daily_sales IS 'Orders and revenue per day.';" in sql
    assert "COMMENT ON COLUMN shop_daily_sales.revenue IS 'Order value. Unit: money in the row''s currency.';" in sql
    assert "COMMENT ON COLUMN shop_state.key IS NULL;" in comments.postgres_comments_down_sql(root)
    out = tmp_path / "comments.sql"
    assert cli.main(["build-comments", str(root), "--out", str(out), "--update-manifest"]) == 0
    assert out.read_text() == sql
    manifest = (root / "plugin.yaml").read_text()
    assert comments.DATASETS_START in manifest and manifest.count("name: shop_daily_sales") >= 1
    assert cli.main(["build-comments", str(root), "--out", str(out), "--check"]) == 0
    assert comments.replace_datasets_section(manifest, comments.datasets_yaml(root)) == manifest
    out.write_text("-- old")
    assert cli.main(["build-comments", str(root), "--out", str(out), "--check"]) == 1


def test_clickhouse_comments_change_only_what_differs_and_never_raise(tmp_path):
    sem = json.loads(json.dumps(SEMANTICS))
    sem["tables"]["shop_daily_sales"]["db"] = "clickhouse"
    root = make_plugin(tmp_path / "p", semantics_doc=sem, questions=EIGHT)
    tables = [{"name": "shop_daily_sales", "comment": ""}, {"name": "someone_elses", "comment": ""}]
    cols = [{"table": "shop_daily_sales", "name": "orders", "comment": ""},
            {"table": "shop_daily_sales", "name": "day", "comment": "Sales day. Unit: date."},
            {"table": "someone_elses", "name": "x", "comment": ""}]
    first = comments.clickhouse_statements(root, tables, cols)
    assert first == ["ALTER TABLE `shop_daily_sales` MODIFY COMMENT 'Orders and revenue per day.'",
                     "ALTER TABLE `shop_daily_sales` COMMENT COLUMN `orders` 'Orders placed. Unit: count.'"]
    done_t = [{"name": "shop_daily_sales", "comment": "Orders and revenue per day."}]
    done_c = [{"table": "shop_daily_sales", "name": "orders", "comment": "Orders placed. Unit: count."}]
    assert comments.clickhouse_statements(root, done_t, done_c) == []
    ran: list[str] = []
    result = comments.apply_clickhouse_comments(
        root, query=lambda sql: tables if "system.tables" in sql else cols, execute=ran.append, database="shop")
    assert result == {"statements": 2} and ran == first

    def broken(sql):
        raise RuntimeError("down")

    assert comments.apply_clickhouse_comments(root, broken, ran.append, "shop")["statements"] == 0
    assert "error" in comments.apply_clickhouse_comments(root, broken, ran.append, "shop; DROP")


# ── Part 2: modules, freshness in semantics.yaml, and the starter plugin ────

STARTER = REPO_ROOT / "sdk" / "examples" / "starter-plugin"


def test_a_modules_tables_and_migrations_are_read(tmp_path):
    root = make_plugin(tmp_path / "p", questions=EIGHT)
    mod = root / "modules" / "extra"
    (mod / "storage" / "migrations").mkdir(parents=True)
    (mod / "module.yaml").write_text(yaml.safe_dump({"name": "extra", "databases": {"postgres": {"tables": ["shop_extra"]}}}))
    (mod / "storage" / "migrations" / "001_extra.sql").write_text("CREATE TABLE shop_extra (day DATE, visits INT);")
    files = semantics.load(root)
    assert "shop_extra" in files.declared_tables() and files.created["shop_extra"] == ["day", "visits"]
    with pytest.raises(AssertionError, match="shop_extra.visits"):
        testing.assert_semantics_complete(root)
    assert semantics.score(root)["areas"]["Tables"][0] < 35      # declared, but no datasets: entry yet


def test_freshness_on_a_semantics_table_reaches_the_generated_datasets_and_the_inventory(tmp_path):
    sem = json.loads(json.dumps(SEMANTICS))
    sem["tables"]["shop_state"]["freshness"] = {"updates": "on_sync", "partial_latest": "day"}
    man = json.loads(json.dumps(MANIFEST))
    man["datasets"] = [d for d in man["datasets"] if d["name"] != "shop_state"]
    root = make_plugin(tmp_path / "p", semantics_doc=sem, manifest=man, questions=EIGHT)
    assert errors(root) == []
    state = next(d for d in comments.datasets_block(root) if d["name"] == "shop_state")
    assert state["freshness"] == {"updates": "on_sync", "partial_latest": "day"}
    inv = next(d for d in semantics.inventory(root)["datasets"] if d["name"] == "shop_state")
    assert inv["freshness_note"] == "updates on sync; this day is partial"
    sem["tables"]["shop_state"]["freshness"] = {"partial_latest": "fortnight"}
    assert errors(make_plugin(tmp_path / "bad", semantics_doc=sem, questions=EIGHT))


def test_the_starter_plugin_passes_its_own_checks_and_scores_at_least_80():
    assert semantics.validate(STARTER) == []
    result = semantics.score(STARTER)
    assert result["total"] >= 80, result["items"]
    for check in (testing.assert_semantics_complete, testing.assert_no_stale_descriptions,
                  testing.assert_insights_safe, testing.assert_questions_valid, testing.assert_metrics_valid):
        check(STARTER)
    inv = semantics.inventory(STARTER)
    assert {q["verdict"] for q in inv["questions"]} == set(semantics.VERDICTS)     # every verdict shown
    assert len(inv["questions"]) >= semantics.QUESTIONS_FOR_FULL_MARKS
    assert _schema.check(inv, semantics.schema("inventory")) == []


def test_the_starters_generated_datasets_block_is_up_to_date():
    manifest = (STARTER / "plugin.yaml").read_text()
    assert comments.replace_datasets_section(manifest, comments.datasets_yaml(STARTER)) == manifest


def test_the_starters_commented_ai_example_is_valid_when_uncommented(tmp_path):
    """Authors uncomment it as it is."""
    text = (STARTER / "plugin.yaml").read_text()
    lines = text[text.index("# ai:\n"):].split("\n\n")[0].splitlines()
    block = yaml.safe_load("\n".join(line.removeprefix("# ") for line in lines))["ai"]
    assert block["allowed"] is True and block["exclude_tables"] and block["exclude_columns"]
    files = semantics.load(STARTER)
    files.manifest["ai"] = block
    assert semantics.validate(files) == semantics.validate(STARTER)


def test_a_copy_of_the_starter_fails_when_a_new_column_is_not_described(tmp_path):
    import shutil

    copy = tmp_path / "my-plugin"
    shutil.copytree(STARTER, copy)
    testing.assert_semantics_complete(copy)
    (copy / "storage" / "migrations" / "002_owner.sql").write_text("ALTER TABLE starter_items ADD COLUMN owner TEXT;")
    with pytest.raises(AssertionError, match="starter_items.owner"):
        testing.assert_semantics_complete(copy)
    assert any(g["todo"] == "describe starter_items.owner" for g in semantics.gaps(copy))


def test_the_starters_seed_data_is_synthetic_and_never_loaded_by_a_migration():
    seed = (STARTER / "evals" / "seed" / "seed.sql").read_text()
    assert "Example item" in seed and "@" not in seed
    assert "evals" not in " ".join(semantics.created_columns(STARTER))
    assert set(semantics.created_columns(STARTER)) == {"starter_items", "starter_events", "starter_analytics"}

