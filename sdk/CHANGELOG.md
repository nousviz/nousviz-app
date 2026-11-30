# nousviz-sdk Changelog

The `nousviz-sdk` package is versioned in lockstep with NousViz core for v1.0. See the [main CHANGELOG](../CHANGELOG.md) for the full release story.

## [Unreleased]

### Added

- **`nousviz_sdk.semantics` (P233)**: how a plugin explains its data.
  - JSON Schemas for `evals/questions.yaml`, `metrics.yaml`, `semantics.yaml`,
    `insights.yaml`, a `datasets:` entry and the inventory output, in
    `nousviz_sdk/schemas/`.
  - `validate`, `score` (the 100-point semantic score, moved here from
    nousviz-plugin-authoring), `gaps`, `inventory`, `drift`.
  - `run_data_tests`, `collect_sample_values`, `run_insights`: read-only, on
    a connection the plugin supplies.
  - `semantics.comments`: Postgres and ClickHouse comment builders and the
    generated `datasets:` block.
  - CLI: `python -m nousviz_sdk.semantics score|check|inventory|build-comments`.
- **`nousviz_sdk.testing`**: `assert_semantics_complete`,
  `assert_no_stale_descriptions`, `assert_insights_safe`,
  `assert_questions_valid`, `assert_metrics_valid`.

- **Starter plugin (P233 part 2)**: ships `evals/questions.yaml` (8 golden
  questions covering every verdict), `semantics.yaml`, `metrics.yaml`,
  synthetic `evals/seed/`, a generated `datasets:` block and
  `tests/test_semantics.py`. It scores 100 as shipped.
- **`docs/describing-your-data.md`**: the guide, golden questions first.
- Tables and migrations of a plugin's **modules** (`modules/<name>/`) are
  read; `freshness:` may be set on a table in `semantics.yaml` and is
  carried into the generated `datasets:` block.

- `semantics.source_files(plugin_dir)`: every file `load` reads, so a
  caller that caches `inventory()` (core's semantic index) knows what to
  watch.
- `run_data_tests(..., from_sql=)` and `data_test_queries(..., from_sql)`:
  the caller can say what to read a table from, for example a ClickHouse
  table in the plugin's own database (`db.table FINAL`).

### Changed

- `nousviz_sdk.__version__` is `1.0.0`, matching the package version (it
  still said `0.7.0`). `score()` and `inventory()` report it as
  `scored_with`.
- The score's golden-questions area is now 5 points for 8 valid questions
  and 5 for their key points (was 10 for 8 questions with a verdict or key
  points). Metrics are read from `metrics.yaml`; `semantics.yaml` →
  `metrics:` still works, with a deprecation warning.
- Columns named `key` or `index` are counted as columns.

## [1.0.0] — 2026-05-18

First public release of the Plugin SDK.

Stable contract for plugin authors. Anything imported from `nousviz_sdk` is supported across the v1.x line.

### Exposed surface

- `nousviz_sdk.get_pg_conn` / `dict_cursor` — Postgres connection with per-plugin role permissions
- `nousviz_sdk.get_credential` — fetch encrypted plugin credentials via the credential broker
- `nousviz_sdk.settings.get_setting` / `set_setting` — per-plugin operator settings
- `nousviz_sdk.jobs.heartbeat` / `check_cancelled` / `get_run_id` — sync-job lifecycle
- `nousviz_sdk.sync.BaseSyncScript` — opinionated sync-script base class
- `nousviz_sdk.hooks.HookContext` / `HookResult` — install / uninstall / update lifecycle hooks
- `nousviz_sdk.router_for_plugin` — FastAPI router factory with the correct `/api/plugins/{slug}` prefix
- `nousviz_sdk.log_event` — structured log emitter visible in the operator's Logs page

### Contract

- Plugins **must** import only from `nousviz_sdk`. Anything under `apps.*` is internal.
- Plugins **must not** read other plugins' tables directly — cross-plugin combine happens in the operator's Data Explorer.
- Plugin subprocesses receive a sanitised environment — no `NOUSVIZ_*` variables, no operator secrets.
- Plugin credentials are delivered via single-use broker tokens; the encryption key never enters a plugin process.
