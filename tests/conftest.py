"""Shared test setup.

AI limits (apps/api/src/ai/limits.py) count in Postgres. Tests count in
memory instead, fresh for each test, so they never write to a database
and one test's calls never count against another's. A test of the limits
themselves is marked ``real_ai_limits``.
"""
from __future__ import annotations

import contextlib
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def pytest_configure(config):
    config.addinivalue_line("markers", "real_ai_limits: use the real AI limits (no in-memory stand-in)")


@pytest.fixture(autouse=True)
def _ai_limits_in_memory(request, monkeypatch):
    if request.node.get_closest_marker("real_ai_limits"):
        yield
        return
    from apps.api.src.ai import limits
    counts: dict[str, int] = {}

    def over_limit(key, limit, window_s):
        counts[key] = counts.get(key, 0) + 1
        return counts[key] > limit

    monkeypatch.setattr(limits, "over_limit", over_limit)
    monkeypatch.setattr(limits, "query_slot", lambda *a, **k: contextlib.nullcontext())
    yield
