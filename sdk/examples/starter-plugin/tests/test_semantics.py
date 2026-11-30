"""The plugin explains its data: every table and column is described, the
golden questions are valid, and the KPIs name real columns.

Run from the plugin folder:  pytest tests/

These fail when you add a column without describing it, or a golden question
names a column that doesn't exist. That is the point: fix semantics.yaml (or
the question), don't delete the test.
"""

from pathlib import Path

from nousviz_sdk import semantics, testing

ROOT = Path(__file__).resolve().parents[1]
MIN_SCORE = 80   # raise this as the plugin matures


def test_every_table_and_column_is_described():
    testing.assert_semantics_complete(ROOT)


def test_nothing_is_described_that_does_not_exist():
    testing.assert_no_stale_descriptions(ROOT)


def test_insights_are_safe_on_an_empty_install():
    testing.assert_insights_safe(ROOT)


def test_golden_questions_are_valid():
    testing.assert_questions_valid(ROOT)


def test_metrics_name_real_columns():
    testing.assert_metrics_valid(ROOT)


def test_semantic_score():
    result = semantics.score(ROOT)
    todo = [t for item in result["items"] for t in item["todo"]]
    assert result["total"] >= MIN_SCORE, f"score {result['total']} < {MIN_SCORE}; next: {todo[:5]}"
