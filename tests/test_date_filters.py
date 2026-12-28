"""Date filters on dashboards: {{date_from}} / {{date_to}} in widget SQL
(apps/api/src/date_filter.py). The web app's copy is tested in
apps/web/src/lib/dateFilter.test.ts."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src import date_filter  # noqa: E402
from apps.api.src.mcp import data  # noqa: E402

TODAY = date(2026, 12, 25)


def test_a_period_is_its_first_day_and_the_day_after_today():
    assert date_filter.window("7d", TODAY) == (date(2026, 12, 19), date(2026, 12, 26))
    assert date_filter.window(None, TODAY) == (date(2026, 11, 26), date(2026, 12, 26))
    assert date_filter.window("1y", TODAY)[0] == date(2025, 12, 26)
    assert date_filter.window("nonsense", TODAY) == date_filter.window("30d", TODAY)


def test_placeholders_become_date_literals_quoted_or_not():
    sql = "SELECT 1 WHERE d >= {{date_from}} AND d < '{{ date_to }}'"
    assert date_filter.uses_dates(sql) and not date_filter.uses_dates("SELECT 1")
    assert date_filter.apply(sql, "7d", TODAY) == "SELECT 1 WHERE d >= '2026-12-19' AND d < '2026-12-26'"
    assert date_filter.apply("SELECT '{{x}}'", "7d", TODAY) == "SELECT '{{x}}'"


def test_the_saved_default_is_read_from_the_layout():
    assert date_filter.default_of({"date_filter": {"default": "90d"}}) == "90d"
    assert date_filter.default_of({"date_filter": {"default": "bad"}}) == "30d"
    assert date_filter.default_of({"date_filter": None}) is None
    assert date_filter.default_of({}) is None and date_filter.default_of(None) is None


def test_every_ai_query_fills_the_placeholders(monkeypatch):
    ran = []
    monkeypatch.setattr(data, "_run_nousviz", lambda scope, sql, max_rows, params: ran.append(sql))
    from apps.api.src.ai import limits
    from contextlib import nullcontext
    monkeypatch.setattr(limits, "query_slot", lambda key: nullcontext())
    scope = data.Scope(user={"id": "u1"}, client_name="x", plugins=frozenset(), connections={})
    source = data.resolve_source(scope, None)
    data.run_sql(scope, source, "SELECT 1 WHERE d >= {{date_from}}", max_rows=5, period="7d")
    assert "{{" not in ran[0] and ran[0].startswith("SELECT 1 WHERE d >= '")


def test_the_web_app_and_the_server_agree_on_the_placeholders():
    web = (REPO / "apps/web/src/lib/dateFilter.ts").read_text()
    assert r"'?\{\{\s*date_(from|to)\s*\}\}'?" in web
    assert date_filter._PLACEHOLDER.pattern == r"'?\{\{\s*date_(from|to)\s*\}\}'?"
    for preset, days in date_filter.PRESETS.items():
        assert f'id: "{preset}"' in web and f"days: {days} }}" in web
