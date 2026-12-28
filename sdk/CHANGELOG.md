# nousviz-sdk Changelog

The `nousviz-sdk` package has its own version and its own releases. A tag `sdk-vX.Y.Z` publishes only the SDK to PyPI, so it can ship between core releases; a core release publishes the SDK version it contains, unless PyPI already has it. `nousviz_sdk.REQUIRES_CORE` names the oldest core a given SDK works with. See the [main CHANGELOG](../CHANGELOG.md) for core.

## [Unreleased]

### Added

- **`semantics check` covers the `ai:` block of `plugin.yaml`**, which lets
  AI apps read the plugin (`allowed: true`; the default is false) and hides
  tables and columns from them. A wrong format or a table the plugin
  doesn't declare for Postgres is an error; a column no migration creates, or
  lists without `allowed: true`, is a warning. A misspelled name hides nothing, so check yours.
  - `testing.assert_semantics_complete` fails on those errors too.
  - The format is published as `nousviz_sdk/schemas/ai.schema.json`.
- The data guide explains what AI may read, and the starter plugin has a
  commented `ai:` example.

## [1.3.0] — 2026-11-30

Ships with core v1.2.0. Works on core v1.1.0 too, where the new function
answers "unknown".

### Added

- **`nousviz_sdk.jobs.runner_status()` (B350)**: whether core's scheduler
  and jobs worker are running, and how many runs are queued. A run queued
  while they are stopped (for example after a server restart that did not
  bring them back) waits without any error, so a plugin with its own sync
  button can now say so, in the same way core's Sync card does.
  - Returns `ok`, `scheduler_alive`, `worker_alive`, `last_seen`, `queued`
    and `oldest_queued_seconds`.
  - A flag is `None` when it is not known: a core older than v1.2.0, a
    process that has never reported, or a database that could not be read.
    Only `False` means "not running".
  - Never raises. Cached for 30 seconds.
  - A plugin that relies on core's Sync card needs nothing.

## [1.2.0] — 2026-11-30

The first release since 1.0.0. There was no 1.1.0: the SDK's number did not
move with core v1.1.0.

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
- **`nousviz_sdk.REQUIRES_CORE`** (`">=1.1.0"`): the oldest NousViz core
  this SDK works with. Core checks it when it loads plugins. If core is
  older, the plugins still load, and the log and `/api/health` say which
  version is needed.
- **SDK-only releases.** A tag `sdk-vX.Y.Z` publishes this package to PyPI
  without a core release.

### Changed

- `nousviz_sdk.__version__` matches the package version (it still said
  `0.7.0` in 1.0.0). `score()` and `inventory()` report it as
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
