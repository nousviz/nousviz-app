"""nousviz_sdk.semantics — how a plugin explains its data (P233).

The single definition of the plugin data-description format: the file
formats (as JSON Schemas), the checks, the 100-point score and the
inventory that the plugin builder, the data guide, agents and MCP read.

    from nousviz_sdk import semantics

    semantics.validate(plugin_dir)    # every problem, with file, path and fix
    semantics.score(plugin_dir)       # out of 100, by area
    semantics.gaps(plugin_dir)        # what to add, largest gain first
    semantics.inventory(plugin_dir)   # datasets, columns, metrics, questions, score
    semantics.drift(plugin_dir, live_columns)

Command line:

    python -m nousviz_sdk.semantics score|check|inventory|build-comments <plugin-dir>

A plugin describes its data in files, starting from the questions its
users ask:

    evals/questions.yaml   golden questions, each with a verdict
    plugin.yaml            databases: and datasets: (tables, freshness)
    semantics.yaml         tables, columns, rules, glossary, data tests
    metrics.yaml           certified KPIs, one SQL expression each
    insights.yaml          queries core runs

Every file is optional: a plugin without them installs and runs, and scores
0 for the missing areas. ``validate``, ``score``, ``gaps`` and ``inventory``
read files only (no database, no network). ``drift`` takes the live columns
from its caller, and the helpers in ``semantics.datatests`` run on a
connection the caller supplies.
"""

from __future__ import annotations

from . import comments, datatests
from ._files import (
    CONTEXT_SECTIONS,
    SHARED_DIMENSIONS,
    UNIT_TEXT,
    VERDICTS,
    PluginFiles,
    created_columns,
    load,
    resolve_data,
    source_files,
)
from ._schema import NAMES as SCHEMA_NAMES
from ._schema import SCHEMA_DIR, schema
from ._score import QUESTIONS_FOR_FULL_MARKS, drift, freshness_note, gaps, inventory, score, valid_questions
from ._validate import validate
from .datatests import collect_sample_values, dbapi_runner, run_data_tests, run_insights

__all__ = [
    "CONTEXT_SECTIONS", "QUESTIONS_FOR_FULL_MARKS", "SCHEMA_DIR", "SCHEMA_NAMES", "SHARED_DIMENSIONS",
    "UNIT_TEXT", "VERDICTS", "PluginFiles",
    "collect_sample_values", "comments", "created_columns", "datatests", "dbapi_runner", "drift",
    "freshness_note", "gaps", "inventory", "load", "resolve_data", "run_data_tests", "run_insights",
    "schema", "score", "source_files", "valid_questions", "validate",
]
