"""D18: the licence lists keep up with what NousViz installs."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NOTICE = (REPO / "NOTICE").read_text(encoding="utf-8").lower()
SUMMARY = (REPO / "THIRD-PARTY-LICENSES.md").read_text(encoding="utf-8")

# Packages NOTICE lists under their product name.
LISTED_AS = {
    "react-router-dom": "react router dom", "react-dom": "react dom", "react-markdown": "react markdown",
    "react-grid-layout": "react grid layout", "lucide-react": "lucide react", "tailwindcss": "tailwind css",
    "@tanstack/react-query": "tanstack react query", "@fontsource-variable/geist-mono": "geist mono",
    "@fontsource-variable/instrument-sans": "instrument sans", "@fontsource-variable/inter": "inter  ",
    "@fontsource-variable/manrope": "manrope", "psycopg2-binary": "psycopg2-binary wheel",
}


def _missing(names) -> list[str]:
    return [n for n in names if re.search(r"(?m)^[ (]*" + re.escape(LISTED_AS.get(n, n).lower()), NOTICE) is None]


def test_every_direct_web_dependency_is_listed():
    pkg = json.loads((REPO / "apps/web/package.json").read_text())
    names = [n for n in (*pkg["dependencies"], *pkg["devDependencies"])
             if not n.startswith(("@nousviz/", "@types/"))]
    assert names and _missing(names) == []


def test_every_direct_python_dependency_is_listed():
    lines = (REPO / "apps/api/requirements.txt").read_text().splitlines()
    names = [m.group(0).lower() for ln in lines if (m := re.match(r"[A-Za-z][\w.-]*", ln))]
    assert names and _missing(names) == []


def test_psycopg2_is_lgpl_in_both_lists():
    row = next(ln for ln in NOTICE.splitlines() if ln.startswith("psycopg2"))
    assert "lgpl-3.0-or-later" in row
    rows = [ln for ln in SUMMARY.splitlines() if ln.startswith("|") and "psycopg2" in ln]
    assert len(rows) == 1 and "LGPL-3.0-or-later" in rows[0]


def test_published_packages_carry_the_licence_text():
    text = (REPO / "LICENSE").read_text()
    for p in ("packages/client-py", "packages/client-ts"):
        assert (REPO / p / "LICENSE").read_text() == text, p
    assert "Permission is hereby granted" in (REPO / "sdk" / "LICENSE").read_text()
