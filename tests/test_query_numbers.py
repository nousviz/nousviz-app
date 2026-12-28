"""ClickHouse quotes 64-bit integers in JSON and MySQL returns
Decimal; dashboards got text where charts need numbers."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from apps.api.src.query_drivers import _jsonable, clickhouse_rows  # noqa: E402


def test_clickhouse_wide_integers_become_numbers():
    data = {"meta": [{"name": "n", "type": "UInt64"}, {"name": "s", "type": "Nullable(Int64)"},
                     {"name": "c", "type": "LowCardinality(String)"}, {"name": "x", "type": "UInt32"}],
            "data": [{"n": "18000", "s": "-5", "c": "42", "x": 7}, {"n": "1", "s": None, "c": "a", "x": 1}]}
    assert clickhouse_rows(data) == [{"n": 18000, "s": -5, "c": "42", "x": 7}, {"n": 1, "s": None, "c": "a", "x": 1}]


def test_integers_too_big_for_javascript_stay_text():
    big = str(2 ** 63 - 1)
    rows = clickhouse_rows({"meta": [{"name": "h", "type": "UInt64"}], "data": [{"h": big}, {"h": "12"}]})
    assert rows == [{"h": big}, {"h": 12}]


def test_no_meta_or_no_rows_is_harmless():
    assert clickhouse_rows({}) == []
    assert clickhouse_rows({"data": [{"a": "1"}]}) == [{"a": "1"}]


def test_mysql_decimals_become_numbers():
    assert _jsonable(Decimal("2988717.80")) == 2988717.8
