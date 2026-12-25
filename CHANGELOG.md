# Changelog

All notable changes to NousViz will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). NousViz adheres to [Semantic Versioning](https://semver.org/) — `MAJOR.MINOR.PATCH`.

## [Unreleased]

### Added

- **AI integrations: use NousViz data from AI apps.** Claude, ChatGPT,
  Claude Code, Cursor, VS Code, Codex, Gemini CLI, Windsurf, n8n, Zapier and
  any other MCP client can connect to the NousViz MCP server at `/mcp`.
  Settings → AI integrations shows each app's logo and its own way in:
  Add to Cursor / Add to VS Code buttons that open the app and add NousViz,
  buttons that open Claude's and ChatGPT's connector settings, and commands
  for Claude Code and Codex. A Custom tab covers your own agents: a config
  for any MCP client, and ready-to-run Python and TypeScript (official MCP
  SDKs) and curl examples. It lists the apps you have signed in to, with
  Disconnect.
  - Apps sign in with your NousViz account and you approve them on a consent
    screen. NousViz is its own OAuth 2.1 server: PKCE, client metadata
    documents and dynamic registration. Access tokens last an hour and
    refresh on their own; an app stays connected until it is disconnected.
    Only hashes of tokens are stored.
  - The consent screen shows the app's logo joined to NousViz's. Only an
    app whose metadata is served from its maker's own site gets the maker's
    logo; one that only gives a name gets the generic MCP logo.
  - Apps that can't sign in, and servers without https, use one of your API
    keys from Settings → Security. The same key works in every AI app.
  - The page tells you what can reach your server: Claude and ChatGPT
    connect from the internet and need public https. On a LAN server over
    http, coding tools on your network connect with an API key. Opening the
    server URL in a browser shows this page.
  - An AI app never sees more than you can see yourself, and it is never an
    admin. Besides reading, it can only create dashboards for you.
  - Tools: `nousviz_whoami`, and the data and dashboard tools below.
- **AI access per person** (superadmin). In System → Users, the AI button on
  each person's row turns AI on for them and picks which of their plugins and
  MySQL / ClickHouse connections their AI may use: specific ones, or all,
  including ones added later. It also lists their connected apps. Nobody's
  AI can use a plugin nobody picked, so a plugin installed later stays away
  from AI. A plugin's author can rule it out, or hide tables and columns,
  with an `ai:` block in `plugin.yaml`. Utility plugins are never offered.
  New permissions: `mcp.use` (the superadmin role; anyone else is turned on
  per person) and `mcp.manage`. Turning AI off disconnects their apps and
  their API keys stop working for AI at once; deactivating them also
  revokes their keys.
- **Everyone has their own API keys** in Settings → Security, for AI apps.
  A personal key works only for AI apps (`/mcp`), with its owner's AI
  access; the `X-API-Key` header refuses it. Shared keys for scripts
  (`X-API-Key`) are still admin-only, listed for admins only.
- **Dashboard widgets can run on a ClickHouse or MySQL connection.** In the
  dashboard builder, a widget's new "Run on" choice picks NousViz data or any
  ClickHouse / MySQL connection you may query; the widget then takes SQL
  written for that database. It shows only when you have such a connection.
  People who view the dashboard need access to that connection too.
  `GET /api/query/connections` lists the connections the caller may query.
- **AI apps can read and compare NousViz data.** Four new MCP tools, all
  read-only:
  - `nousviz_list_tables`: the plugin tables the person's AI may read, with
    each dataset's label, grain and row count, or a connection's tables.
  - `nousviz_describe_table`: columns and types, the plugin's notes on how
    to read the table (which rows to leave out, freshness) and sample rows.
  - `nousviz_query`: one SELECT on plugin data or on a picked MySQL /
    ClickHouse connection; 100 rows by default, at most 1000.
  - `nousviz_compare`: metrics between two date ranges, in total or per
    group, with the change and % change, in one query on any engine.
  - Results are compact for the AI's context: one column list, rows as
    lists, text over 500 characters cut, about 15k tokens at most, with a
    note saying what was left out.
  - Plugin data is read as a new Postgres role, `nousviz_ai`. NousViz
    grants it each plugin's tables when the server starts and on every
    plugin install or update, leaving out what the plugin's `ai:` block
    hides: a hidden column gets no grant, so Postgres refuses any query
    that touches it, however it is written. AI SQL can't read system
    catalogs or data schemas either.
  - Each connected app may make 60 tool calls a minute
    (`NOUSVIZ_MCP_CALLS_PER_MINUTE`). Every call is in System → Logs
    (source `ai`): the app, the tool, its SQL, the rows returned and any
    error. So are AI apps connecting and disconnecting, and changes to AI
    access.
  - Deploy: run migration `088_ai_query_role.sql` as the postgres
    superuser (`scripts/update.sh` does), then restart the API.
- **AI apps can build dashboards.** Five new MCP tools:
  - `nousviz_create_dashboard`: a dashboard of KPIs, line / bar / stacked
    bar charts, tables, headings and text, laid out on the dashboard grid.
    Each widget can read plugin data or a picked MySQL / ClickHouse
    connection. Every widget's SQL is run before anything is saved, and an
    error names the widget, so the AI can fix it. It returns the link.
  - `nousviz_update_dashboard`: renames a dashboard, adds widgets or
    changes widgets by number, on any dashboard the person may edit in
    NousViz, whoever made it. A change made while someone saves the same
    dashboard in the builder is refused, so neither overwrites the other.
  - Removing widgets, replacing all of them, and `nousviz_delete_dashboard`
    are for superadmins only. The web app's own rules are unchanged.
  - `nousviz_list_dashboards` and `nousviz_get_dashboard`: the dashboards
    the person may open, which of them they may edit, and one dashboard's
    numbered widgets with their SQL.
  - The dashboard belongs to the person, as if they had built it, and their
    role must be allowed to create dashboards. Others see it as they see
    any dashboard.
  - The consent screen says when the app will be able to create dashboards.
    A new `dashboards` sign-in scope allows it, and API keys have it. Apps
    connected before this change only read until they connect again.
- **Charts in chat.** A new MCP tool, `nousviz_show_chart`, shows a KPI,
  line, bar or stacked bar chart, or a table, from plugin data or a MySQL /
  ClickHouse connection.
  - Apps that support MCP Apps (Claude, ChatGPT, VS Code and others) draw it
    in the conversation, in light or dark. It has a table view, a hover
    readout, and Save to a dashboard, which asks for a new dashboard's name
    or lists the existing dashboards the person may edit.
  - In those apps the AI charts chart-shaped answers (trends, comparisons,
    breakdowns, headline figures) without being asked, but not every reply.
    Other apps, such as Claude Code, get answers in words only.
  - Only dashboards have a page in NousViz, so the AI gives a link only
    when it creates or changes one. A chart in chat is not saved and has no
    link.
  - Dashboards show in the chat too: when the AI creates a dashboard, or
    replaces or adds widgets, apps that draw charts show its KPIs, charts
    and tables at once, with Open in NousViz. The AI's own answer stays
    short; the data goes only to the app.

- **System → Resources shows every connected database.** Each ClickHouse,
  MySQL or Postgres database on the Connections page has a card with its
  memory against its limit, data size, disk, running queries, how often it
  ran out of memory or refused a request since it started, and its largest
  tables. A figure the database doesn't give shows "not available". One that
  is down, slow or refuses the sign-in says so and doesn't hold up the page.
  (P237)
  - A new engine added by a utility plugin appears once its driver has
    `resources()`.
  - `GET /api/system/resources` has a new `databases` list. The other fields
    are unchanged.

- **Date filters on dashboards.** A widget's SQL can use `{{date_from}}`
  and `{{date_to}}`, e.g. `WHERE created_at >= {{date_from}} AND
  created_at < {{date_to}}`. A dashboard with such widgets gets a period
  picker: last 7, 30 or 90 days, last 12 months, or any two days, kept in
  the page's address (`?period=7d`, `?from=…&to=…`). Each placeholder
  becomes a `'YYYY-MM-DD'` literal, so it works on Postgres, MySQL and
  ClickHouse; `{{date_to}}` is the day after the last day.
  - AI apps use them when asked for a period: `nousviz_create_dashboard`
    and `nousviz_update_dashboard` take `date_filter` (`7d`, `30d`, `90d`,
    `1y`; `off` on updates), the period the picker opens on, saved as
    `layout.date_filter`. Widgets' SQL is checked, and shown in the chat,
    for that period. Every AI query accepts the placeholders.
  - SQL written in the builder can use them too. The builder previews
    such widgets for the last 30 days, and saving
    in the builder keeps the dashboard's date filter, AI mark and engine.
- **API keys can expire.** When you create a key in Settings → Security,
  choose 30 days, 90 days, a year or never (90 days is preselected). The
  list shows when each key expires and warns 7 days before. A server-wide
  cap, off unless set, limits every key (`NOUSVIZ_API_KEY_MAX_DAYS`) and
  every AI app connection (`NOUSVIZ_AI_CONNECTION_MAX_DAYS`), counted from
  when it was made, so it applies to existing keys and connections too.
  Settings → AI integrations shows when each connection expires. Migration
  `090_api_key_expiry.sql` adds `api_keys.expires_at`.
- **Dashboards made by an AI app say so.** The dashboard page and its card
  on Dashboards show "Made by <app>". Saving the dashboard in the builder
  keeps the mark.
- **The builder checks for changes made since you opened it.** If someone,
  or an AI app, saved the dashboard in the meantime, Save says so and offers
  Reload or Save anyway, instead of replacing their changes without a word.
  `PUT /api/dashboards/{slug}` takes an optional `base_updated_at` and
  answers 409 when it no longer matches.

### Fixed

- **ClickHouse installed on this server now has a working connection.** The
  install script generates a password and writes it to `.env`, but the
  default connection was created without it, so it couldn't sign in. NousViz
  now reads the script's settings back and stores them, password encrypted,
  in the default connection. An existing passwordless default for the same
  server is repaired on reinstall, or by saving the ClickHouse settings form.
  A reinstall keeps the existing password.
- **ClickHouse is installed from a pinned, verified release.** The script
  downloaded the newest development build each time, unchecked. It now
  installs ClickHouse 26.8.76.5 LTS and checks the download against the
  SHA-512 recorded in the script; a mismatch installs nothing. An existing
  binary is kept, so a reinstall never changes the version under existing
  data. Installing on macOS is no longer offered: run ClickHouse yourself
  and connect to it.
- **ClickHouse installed on this server answers queries.** Recent versions
  measure memory from the cgroup, and a server started from a user session
  (PM2, a shell) shares it with the API, vite and the workers: ClickHouse
  counted their memory against its own limit and refused every query with
  MEMORY_LIMIT_EXCEEDED right after startup. The config now sets
  `memory_worker_use_cgroup` to false, so it counts only its own memory.
- **The ClickHouse utility can connect to a server you already run.**
  Installing it asks "Install ClickHouse on this server" or "Connect to an
  existing ClickHouse"; the second downloads and starts nothing, and you
  enter the server in its Settings. Utilities declare these choices with
  `install_modes:` in plugin.yaml.
- **A database utility's health is its saved connection.** With no saved
  connection, MySQL and ClickHouse show "Not set up yet: open … → Settings"
  instead of asking the utility's script, which could only see `.env`.
  Other utilities' health scripts no longer get NousViz's own secrets.
  The MySQL and ClickHouse scripts, for manual checks, read `.env` only when
  the environment has no settings, no longer need the `mysql` client, keep
  the password off the command line and name no host in errors.
- **A plugin that needs a utility says which one.** Its page marks each
  needed utility as installed or "Not installed", with a link to install it,
  and the refusal names the utility ("This plugin needs ClickHouse…").
- **Installing the MySQL utility no longer leaves a connection that can't
  sign in.** Install used to create "MySQL (Default)" for localhost:3306 with
  no username or password. Now a utility's default connection is created at
  install only when its own defaults fill every required field (ClickHouse
  still is); otherwise saving the utility's settings form creates it.
  - The form edits the default connection in use: it shows that
    connection's host, port, user and database, and saving updates it, so
    an older install's broken default is corrected on the next save.
  - Saving tests the connection first. If it can't connect, or a required
    field is empty, nothing is saved and the form says why, so a typo
    never breaks the connection dashboards use.
  - The password is stored encrypted, like every other connection's, and
    the form's password field is masked while typing.
  - Testing a ClickHouse connection now sends its username and password.
- **Deleting a dashboard in the web app removes its grants.** Grants are
  keyed by slug, so they were left behind and a later dashboard with the
  same slug inherited them.
- **The dashboard list does one permission lookup, not one per dashboard,**
  when the dashboard policy is "allow" (the default).
- **Health shows a MySQL or ClickHouse database set up on the Connections
  page as connected.** The check asked the utility plugin's script, which
  only reads the server's `.env`, so MySQL said "not configured" while its
  queries and its System → Resources figures worked. Now the saved
  connection is checked, with the same driver queries use; a database that
  is down or refuses the password says so. The plugin's script still runs
  when no connection is saved.
- **Big numbers from ClickHouse and decimals from MySQL arrive as numbers.**
  ClickHouse sends 64-bit integers (`count()`, `sum()` of integers) as text
  and MySQL decimals were turned into text, so a KPI or chart on them got
  strings. They are now numbers in `/api/query` and in AI results. A
  ClickHouse integer too big for JavaScript stays text.
- **ClickHouse and MySQL queries no longer fail when no connection is
  marked default.** `/api/query` runs on the connection it is asked for
  (new optional `connection_id`), else the engine's default, else its oldest
  active connection, as alerts already did. A connection that is turned off
  is refused.

- **Saved dashboards list, save and chart again in local development.**
  The Dashboards page listed nothing and a new dashboard could not be
  saved when the web app and the API ran on different ports. A chart built
  from custom SQL showed data in the builder preview and nothing once
  saved. (B353)
  - The web app now calls `/api/dashboards/`, the route the API declares,
    so there is no redirect for the browser to block.
  - A saved chart with no axes uses the first column as X and the numeric
    columns as Y, as the builder preview does.
  - A user dashboard no longer requests plugin details with an empty id.
  - Widget Picker items are keyed on name and position, so two plugins or
    tables with the same name no longer produce a duplicate-key warning.
  - Contributed by Ravi Kumar Avula (#78).
- **Opening a table in the Data Explorer no longer crashes.**
  Every table page threw "Cannot read properties of undefined (reading
  'length')" as soon as it showed its loading skeleton. The skeleton's keys
  used `Database.name.length`, but the lucide icon is an object with no
  `name`.
  - The skeleton rows now use a plain index key; the unused import is gone.
  - Test: `apps/web/src/pages/ConnectionTableRowsPage.test.tsx`.
- **The Settings tab of a utility plugin no longer crashes.**
  Opening Settings for Webhooks, ClickHouse, MySQL or ML Runtime replaced
  the page with an error screen: "Rendered fewer hooks than expected". The
  sync card is drawn before the plugin manifest loads, then learns the
  plugin is a utility and returns early, but B350 had put a hook below that
  early return.
  - The early return now sits below the last hook in `SyncStatusCard`.
  - Test: `apps/web/src/components/plugins/SyncStatusCard.test.tsx`.
- **A fresh install can no longer finish setup with no way to create the admin.**
  If the setup wizard was closed before the Security step created the first
  account, the app opened a dashboard where every request returned 403 and
  never showed the register form, because the sign-in screen was skipped
  whenever `AUTH_REQUIRED=false`.
  - The first-admin form now appears whenever no account exists, whatever
    `AUTH_REQUIRED` says (`lib/auth-state.ts`, used by `AuthGate`).
  - The wizard's last screen says that the admin account is missing instead
    of telling you to edit `.env`.
  - Test: `apps/web/src/lib/auth-state.test.ts`.
- **The Shares page no longer fails with a 500 (migration 083).**
  `GET /api/shares` and `PATCH /api/shares/{id}` use `shared_links.notes`,
  but no migration ever created the column, so on every install the list
  failed with `column "notes" does not exist`.
  - New migration `083_shared_links_notes.sql` adds the nullable column
    (idempotent; rollback in `083_shared_links_notes_down.sql`).
  - Test: `tests/test_shared_links_notes.py`.

- **The app now says so when background jobs are not running (B350).**
  Syncs and alerts are run by the scheduler, the jobs worker and the
  alert runner, outside the API. After a server restart that did not
  bring them back, the app stayed online, nothing synced, and nothing
  said so; "Sync now" answered "queued" and the run waited for ever.
  - Each process now reports that it is alive (new table
    `process_heartbeats`, three rows; one small write every 30 seconds).
  - A banner on every page, for every signed-in user. Administrators get
    the steps (`pm2 status`, `pm2 resurrect`); other users are asked to
    tell an administrator.
  - A milder banner when only the alert runner has stopped (no run for 2
    hours): syncs still run, but no alert is sent.
  - "Sync now" and the Sync card say that a run is queued but will not
    start; System → Jobs marks queued runs as waiting for a worker.
  - `GET /api/health/background` (signed in) gives the detail.
    `GET /api/health/background/ok` needs no sign-in and returns only
    `{"ok": true}` or 503 `{"ok": false}`, for an outside uptime monitor.
  - System → Health gains "Background jobs" and "Start at boot (pm2)";
    both go to the health alert email.
  - `scripts/setup.sh` runs the `pm2 startup` command itself when it can
    (root, or `sudo` without a password) and otherwise prints it with a
    plain warning. `scripts/update.sh` prints the same warning.
  - `scripts/update.sh` now restarts `scheduler` and `jobs-worker` too.
    Until now an update left them running the old code.
  - `nousviz_sdk.jobs.runner_status()` (SDK 1.3.0) gives a plugin the same
    answer for its own sync button.
  - `docs/startup.md` has a section "After a server restart", and now
    says that plugin schedules run in the Postgres server's time zone.
- **The docs and `nousviz mcp-setup` no longer point at an MCP server that
  isn't in the repository (B349).** `apps/mcp/` was never part of this
  repo. README, CONTRIBUTING and `core/README.md` now say MCP will ship as
  a bundled utility plugin served over HTTP at `/api/mcp` (MC-701).
  `nousviz mcp-setup` prints how to connect an agent (address and API key)
  and no longer writes a Claude Desktop config that named a missing server
  and passed ClickHouse credentials to it. `nousviz setup` no longer
  installs the unused `mcp` Python package.
- **A release no longer fails at PyPI when the SDK's version hasn't
  changed (P233 part 4).** Every release since 1.0.0 tried to upload
  `nousviz-sdk` 1.0.0 again and PyPI refused it, so the PyPI step failed
  each time. A version PyPI already has is now skipped.

### Changed

- **UI fonts are served by NousViz itself; nothing loads from Google Fonts
  (P232).** The same four fonts (Instrument Sans, Manrope, Inter, Geist
  Mono; all SIL Open Font License) are bundled from `@fontsource-variable`
  packages, so pages no longer send viewers' IP addresses to Google and
  render the same offline. The CSP in `infra/nginx*.conf` no longer allows
  the Google hosts. Table cells use tabular figures so number columns line
  up. A test fails if a Google Fonts host comes back.
- **PyPI publishing uses Trusted Publishing (P233 part 4).** The release
  workflow no longer reads a `PYPI_API_TOKEN` secret: PyPI accepts the
  workflow's own identity. Each PyPI project (`nousviz-sdk`,
  `nousviz-client`) must list `release.yml` in `nousviz/nousviz-app`,
  environment `pypi`, as a trusted publisher. The packages are built in one
  job and uploaded by another that runs no build.
- **npm publishing uses Trusted Publishing, and each version waits for a
  maintainer's approval (B352).** The release workflow no longer reads the
  `NPM_TOKEN` secret, which had expired: npm limits tokens that can publish
  to 90 days. On a core tag it stages `@nousviz/client` with
  `npm stage publish` (with provenance). The version goes live when a
  maintainer approves it on npmjs.com → Staged Packages, with 2FA. A version
  npm already has is skipped. `@nousviz/client` must list `release.yml` in
  `nousviz/nousviz-app`, no environment, as a trusted publisher. The hand-run
  `publish-sdk-npm.yml` workflow is removed: the clients follow core's version,
  so a core tag is the one way to publish them.
- **`nousviz-sdk` is version 1.2.0**, the first release since 1.0.0 and the
  first with `nousviz_sdk.semantics`. See `sdk/CHANGELOG.md`.
- **Update checks look at core release tags only.** `install.sh`,
  `scripts/update.sh` and the "update available" check ignore `sdk-v*`
  tags.

### Added

- **NousViz reads what each plugin says about its data, and shows it
  (P233, part 3).** Core keeps a semantic index in memory: for every
  installed plugin, the tables and columns with their descriptions, the
  certified metrics, the golden questions with verdicts, and the 100-point
  semantic score, all read from the plugin's own files through
  `nousviz_sdk.semantics`. Nothing is copied into the database, and an
  entry is rebuilt when a file changes, so a plugin update shows at once.
  - **Data guide**: a tab on every plugin, and Datasets → Data guide.
    *Using the data* lists what you can ask (by verdict), key numbers,
    tables with freshness and columns, and what the data leaves out.
    *Building the plugin* shows the score by area, what to add next and
    problems in the files.
  - **Test now** (on the Data guide): runs the plugin's read-only data
    tests and compares its described columns with the live ones, on
    Postgres and ClickHouse. Runs only when pressed; stores nothing.
  - The **semantic score** of the installed version shows on its
    marketplace card and on the Datasets page, to everyone who can see the
    plugin. A private plugin's score stays on the installs that have it.
  - API: `GET /api/catalog` (score and counts per plugin),
    `GET /api/catalog/plugins/{plugin_id}` (everything one plugin says
    about its data) and `POST /api/catalog/plugins/{plugin_id}/test`. The
    existing table endpoints now return each table's label, description,
    grain and freshness, and each column's description and unit. Responses
    carry `scored_with`, the SDK version that computed the score.
  - A plugin with none of the description files scores 0 and has no
    questions. Nothing fails.

- **The SDK defines how a plugin explains its data (P233, part 1).**
  `nousviz_sdk.semantics` holds the file formats as JSON Schemas (golden
  questions, certified metrics, table and column meanings, freshness, data
  tests), the checks, the 100-point semantic score and an `inventory()` of
  everything a plugin says about its data, with a command line:
  `python -m nousviz_sdk.semantics score|check|inventory|build-comments`.
  Plugin tests get `assert_semantics_complete`, `assert_questions_valid`
  and three more in `nousviz_sdk.testing`. Every file stays optional; a
  plugin without them installs and runs as before.
- **The starter plugin explains its own data, and there is a guide (P233,
  part 2).** `sdk/examples/starter-plugin/` now ships golden questions,
  `semantics.yaml`, `metrics.yaml`, made-up seed data and a test that fails
  when a new column isn't described; it scores 100. The guide is
  `sdk/docs/describing-your-data.md`. The core data guide and SDK-only
  releases follow in later parts.
- **Plugin routes can require re-authentication, and plugins can declare a
  `reveal_secrets` permission (B348).** In a `plugin.yaml` `permissions:`
  route rule, `step_up: true` makes core run its step-up check (B236)
  before the plugin handler: without a password confirmation in the last
  5 minutes the caller gets core's 401 `stepup_required`, and API keys are
  refused. The new `level: reveal_secrets` maps to
  `plugin.<slug>.reveal_secrets`: it is marked sensitive in
  `/system/permissions`, granted to no role by default (not even admin),
  only valid on non-GET rules, and every successful call writes a
  `revealed` row to `credential_audit_log` (user, plugin, route). Plugin
  widgets get `window.NousViz.widgets.withStepUp(fetchFn)`, which shows the
  host's password prompt and retries once. Plugins without these fields
  behave as before. No database migration.
- **The SDK can be released on its own (P233 part 4).** A tag `sdk-vX.Y.Z`
  publishes only `nousviz-sdk` to PyPI and creates a GitHub release from
  `sdk/CHANGELOG.md`, with no core release. The tag must match the version
  in `sdk/pyproject.toml` and `nousviz_sdk.__version__`, and the changelog
  must have that version's section; both are checked before anything is
  published. Running the Release workflow by hand builds and checks the
  packages and publishes nothing.
- **The SDK names the oldest core it works with
  (`nousviz_sdk.REQUIRES_CORE`, P233 part 4).** Core compares it with its
  own version when it loads plugins. If core is older, the plugins still
  load, a warning in the log names both versions and the fix, and
  `/api/health` carries it as `runtime.sdk.core_problem` next to
  `runtime.sdk.requires_core`.

### Security

- **Rate limits use the address nginx saw.** The sign-in, step-up,
  password reset, share link password and plugin install limits keyed on
  the first X-Forwarded-For entry, which a client can write, so changing it
  on each try got around them. They now use X-Real-IP or the last
  X-Forwarded-For entry, and only when the request came through nginx on
  the same machine; otherwise the connecting address. Sessions and the
  activity log record the same address.
- **Pages carry a full Content Security Policy.** The nginx configs sent
  only `frame-ancestors`. Pages now allow scripts, styles, fonts and API
  calls from NousViz itself only, no plugins (`object-src 'none'`), and no
  forms or `<base>` pointing elsewhere. Images may come from https (plugin
  logos). Embed pages stay frameable by any site.
- **ClickHouse SQL can no longer reach other servers or files.** Table
  functions such as `url()`, `file()`, `remote()` and `s3()` let a query
  fetch any address from the ClickHouse server, with table data inside
  the address, so data could be sent out. ClickHouse now parses each query
  first (`EXPLAIN AST`, which runs nothing), and only plain SELECTs with
  harmless table functions (`numbers`, `values`, …) run. Quoted system
  tables (`"system"."query_log"`) and SETTINGS clauses, which could lift
  NousViz's limits, are refused too. Applies to the query page,
  dashboards and AI apps.
- **MySQL SQL can't hold locks or change its own limits.** Locking reads
  (`FOR UPDATE`), `GET_LOCK`, optimizer hints, `/*! */` comments, file
  access and `INTO` variables are refused.
- **One query can't fill the API's memory.** MySQL results are streamed
  and stop at the row limit; ClickHouse answers over 64 MB fail with a
  message to aggregate. `/api/query` now runs MySQL and ClickHouse queries
  in a worker thread, so a slow one no longer holds up the API's other
  requests.
- **AI limits are shared by every API worker.** Tool calls per app are
  counted in Postgres, and one person's apps may run at most 3 queries at
  once (`NOUSVIZ_MCP_CONCURRENT_QUERIES`). Failed sign-ins are limited per
  address, app registrations to 20 a day per address, and the nginx
  configs limit requests per address to `/mcp` and the OAuth endpoints.
  Deploy: migration `089_ai_limits.sql`, and copy the nginx config again.
- **Sign-in tokens can't be used twice at once.** A refresh token or
  sign-in code used by two requests at the same moment now succeeds once.
- **The app metadata fetch can't be pointed at the server's network** by
  a DNS name that answers differently the second time.
- **Web-app pages can't be framed by other sites** (clickjacking). nginx
  dropped the X-Frame-Options and CSP headers on every page, because the
  index.html block set its own headers. Embed pages stay frameable. The
  HTTPS config's HSTS header now reaches the pages too.
- **AI dashboards:** people given a dashboard by an explicit grant now see
  it from AI apps too (the check used the dashboard's id where grants use
  its slug). Listing dashboards is one query, and the AI can search it.
- **Safety nets for AI dashboard changes.** Before an AI app deletes a
  dashboard or changes or removes its widgets, a copy of the dashboard goes
  to the Activity log. Deleting also removes its sharing grants, so a later
  dashboard with the same slug doesn't inherit them. Checking widgets stops
  after 2 minutes, one person's AI apps may create 50 dashboards a day
  (`NOUSVIZ_MCP_DASHBOARDS_PER_DAY`), `/mcp` requests are capped at 2 MB,
  and AI tool calls run on their own threads (`NOUSVIZ_MCP_THREADS`), so
  slow AI queries can't hold up the rest of the API.
- Old AI tokens and limit counters are deleted daily by the
  retention worker. `/mcp` and the OAuth endpoints are public at their
  exact paths only.
- **SQL typed in NousViz can no longer read the database's statistics.**
  The `pg_stats` views keep sample values of every column (most common
  values, histograms), so a person limited to some plugins could read
  values from the others' tables through them. `/api/query` and saved
  dashboards now refuse them.
- **MySQL and ClickHouse connections are admin-only until granted.** Each
  connection page has a "Who can query" card where an admin grants a role
  or a person. `/api/query` answers 403 for anyone else. Existing
  connections get no grants on upgrade, so non-admins who queried them
  before need one now.
  - Deploy: run migrations `086_ai_access.sql` and
    `087_connection_grants.sql`, and add the `location = /mcp` and
    `location /.well-known/oauth-` blocks from `infra/nginx.conf` to your
    nginx config. AI apps connect to `/mcp` and find the sign-in server under
    `/.well-known`.
  - `NOUSVIZ_BASE_URL` must be the URL people open NousViz on. AI apps are
    sent there to sign in.

- **SQL written in NousViz runs read-only and can't leave its sandbox (B354).**
  Signed-in `/api/query` calls ran as the app's own database role, guarded
  by a regex. Even the `nousviz_query` sandbox used for other SQL could be
  undone from inside the query: `SELECT 1; RESET ROLE; …` or
  `SELECT set_config('role', session_user, true), query_to_xml('…', …)`
  switched back to the app role and read any table, including stored
  connection passwords and session tokens. A table name built at run time
  (`'conn' || 'ections'`) also got past the regex.
  - Every Postgres query (`apps/api/src/user_sql.py`) must be exactly one
    statement, starting with SELECT, WITH, VALUES or TABLE. A lexer that
    understands quotes, dollar quoting and comments finds the semicolons.
  - Functions that change the role or session, or run SQL given as a
    string, are refused: `set_config`, the `*_to_xml` family, `ts_stat`,
    `dblink`, file and large-object functions, advisory locks.
  - The query runs in a READ ONLY transaction as `nousviz_query`, on its
    own connection, so nothing it sets reaches the connection pool. (The
    old code set `statement_timeout` for the whole session on pooled
    connections.)
  - The tables Postgres will read are taken from the query plan, so views,
    quoting and comma joins are all seen. Core tables in `public` are
    refused for every role, admins included. Plugin tables follow the
    user's plugin access; this replaces the FROM/JOIN regex.
  - Migration 085 lets `nousviz_query` read data schemas the app role owns
    outside `public` (a demo or ETL schema), so saved dashboards that read
    them keep working. The API repeats this at startup for schemas created
    later (`NOUSVIZ_QUERY_DATA_SCHEMAS=off` turns that off). The migration
    also removes the role's old `app_logs` grant.
  - Admins can no longer read core tables through `/api/query`.
  - Tests: `tests/test_user_sql_b354.py`.
- **Per-user plugin access applies to every surface that shows plugin data
  (B355).** A viewer or analyst limited to some plugins (B305) was limited
  only in the plugin list, the catalog and Postgres `/api/query`.
  - Every `/api/plugins/<slug>/…` route, core or shipped by the plugin,
    answers 404 for a plugin outside the user's list. Utility plugins and
    admins pass. A core action the role can't do at all (install, update,
    settings, …) still answers 403 with the missing permission, so the
    marketplace says "Permission denied" rather than "Not found".
  - Plugin screens offer install, update, uninstall and trust only to
    users with `plugins.install`, the permission the API checks. Others
    see "Admin only" on install buttons and no uninstall, update or trust
    buttons; the Install Plugin page and its sidebar link say an admin
    installs plugins. The uninstall dialog shows a refusal or failure
    instead of crashing on a 403 from `/uninstall-check` or closing
    without a word on a refused uninstall.
    (`apps/web/src/hooks/useCanManagePlugins.ts`,
    `UninstallPluginModal.test.tsx`)
  - Alerts:
    - list, sources, column and value lookups, preview, create, update,
      delete, test and sparkline check the source's plugin;
    - tables no plugin owns (`auth_audit`, `activity_events`, …) are offered
      only to admins;
    - registered connections need `plugins.configure`, as in the connection
      explorer.
  - Insights and annotations show only plugins the user may see.
  - If the plugin list can't be read, a restricted user now sees no plugin
    data. Before, the lookup failed open and showed every plugin.
  - Tests: `tests/test_access_hardening_b355_b357.py`.
- **User management can't bypass the admin rules, and deactivated users
  lose their API keys (B356).**
  - `PATCH /api/auth/users/{id}` now needs `users.manage_admins` to change
    anything on another admin or superadmin (role, status or name), as
    promote and demote do. Before, any admin could demote, deactivate or
    rename another admin there.
  - Nobody changes their own role or deactivates themselves through PATCH.
    A new role must exist (custom roles are accepted now) and can't
    outrank the person granting it.
  - Role and status changes are written to the activity log.
  - Deactivating a user ends their sessions and revokes their API key.
    Separately, a per-user key now stops working as soon as its user is
    inactive.
  - Listing API keys needs `settings.write`. Before, `settings.read` was
    enough, and every viewer has it. The GitHub token preview shows only
    the last 4 characters (it showed 12).
- **Dashboards record who created them, and the list respects dashboard
  access (B357).**
  - `request.state.user_id` was never set, so every dashboard was saved
    without an owner, and the owner rule of dashboard access never applied.
    The auth middleware now sets it (the effective user while
    impersonating), and creating a dashboard falls back to the signed-in
    user.
  - `GET /api/dashboards` lists only dashboards the user may open.
- **Stored connection passwords are encrypted and can't be read through
  `/api/query`; e-mailed links no longer come from request headers.**
  `SELECT config FROM connections` returned every stored database password
  to any signed-in user (viewers hold `query.run`).
  - `/api/query` and `pg:` alert sources also refuse these tables:
    `connections`, `credentials`, `credential_audit_log`,
    `credential_usage_daily`, `deploy_keys`, `oauth_flows`,
    `user_invites`, `password_reset_tokens` and `plugin_admin_sessions`.
  - `connections.config.password` is stored AES-256-GCM encrypted
    (`enc:v1:…`, the same `NOUSVIZ_ENCRYPTION_KEY` as `credentials`). It is
    decrypted only right before connecting, including for System →
    Resources (P237).
  - Existing plaintext rows keep working until they are saved again;
    `scripts/encrypt_connection_secrets.py` encrypts them all in one pass.
  - Invite and password-reset links were built from the Host / Origin /
    Referer headers when `NOUSVIZ_BASE_URL` was unset, so a forged Host
    poisoned the link. They now use `NOUSVIZ_BASE_URL`, else the first
    non-localhost `CORS_ORIGINS` entry, else `http://localhost:$WEB_PORT`.
  - Tests: `tests/test_connection_secrets_and_base_url.py`,
    `tests/test_database_resources_p237.py`.
- **`/api/query` needs a sign-in for every database (B351).** Anyone
  could send SQL to `/api/query` without signing in and read every table
  that an installed plugin declares (B338 closed this for ClickHouse and
  MySQL only). It is no longer a public route, and the query handler
  refuses anonymous callers itself as well.
  - Signed-in users, plugins, webhooks and OAuth are not affected.
  - Shared dashboard links and the legacy `/embed/` pages, opened without
    signing in, now show "This dashboard's data needs a sign-in." on each
    data panel, and no longer show the panel's SQL. (The `/embed/` pages
    also served plugin data to anyone who opened them directly.) Share links will load their data again without
    a sign-in once P234 (share-scoped panel queries) ships.
  - The post-deploy smoke test now checks that anonymous queries are
    refused. `scripts/e2e-test.py` reads `NOUSVIZ_TEST_API_KEY`.
  - Operators of earlier versions: remove `"/api/query"` from
    `PUBLIC_PREFIXES` in `apps/api/src/middleware/auth.py`, check access
    logs for anonymous `POST /api/query`, and rotate any secret stored in
    a plugin table.

- **Replay-protected webhook signatures (B346).** Signed outbound webhooks
  now send `X-Webhook-Timestamp` (Unix seconds) and `X-Webhook-Signature-V2`
  (hex HMAC-SHA256 of `"{timestamp}." + body`). Consumers can now reject
  replayed deliveries, and NousViz works with Standard Webhooks-style
  receivers. The body-only `X-Webhook-Signature` is unchanged, so existing
  consumers keep working. This covers alert webhooks, job-failure and
  diagnostic alerts, and the endpoint **Test** button, which all now share
  one signer (`webhook_dispatch.sign_headers`). An endpoint with no secret
  still sends no signature headers. No database migration.
- **Inbound webhooks verify the timestamped signature and reject replays
  (B347).** When a request to `POST /api/webhooks/in/{slug}` carries
  `X-Webhook-Timestamp` and `X-Webhook-Signature-V2`, the endpoint checks V2
  only: the timestamp must be within 5 minutes of server time and the
  signature must match, or the request gets 401. It never falls back to the
  body-only `X-Webhook-Signature`, which a captured old delivery also
  carries. The same V2 delivery posted again within 10 minutes gets 409 and
  is not stored. Senders that sign only `X-Webhook-Signature` keep working,
  unless the endpoint turns on the new **Require timestamped signature**
  setting (inbound endpoint settings, off by default). The one change for
  existing senders: a sender that already sends V2 headers with a clock more
  than 5 minutes off now gets 401. Event headers now keep
  `x-webhook-signature-v2` and `x-webhook-timestamp`, and the event list
  shows saved headers. Webhooks plugin migration
  `003_signature_v2` adds `webhook_endpoints.require_signature_v2`; no new
  table.

---

## [1.1.0] — 2026-11-11

### Added

- **Alerts on any database (P230).** Alerts run on Postgres, ClickHouse and
  MySQL sources, and you map your own columns:
  - any date column;
  - a value, or a ratio computed from totals;
  - up to three group-by columns;
  - filters;
  - a minimum volume;
  - a currency column, which makes the alert check each currency on its
    own and never add money across currencies.

  New periods (this month, last full month, last 30 days) and comparisons
  (previous period, same period last month). **Preview** shows what would
  fire, and the SQL, before saving. Plugins can ship ready-made alerts in
  `alerts.yaml`, and keep a dataset out of direct alerts with
  `alertable: false`. Alert definitions and history stay in Postgres; only
  the data being read moves.
- **Insights on any database (P231).** `insights.yaml` queries can set
  `db:` and `connection:`, and run read-only on ClickHouse or MySQL.

### Fixed

- **`nousviz plugin install` works again (nousviz-docs#11).** The CLI called a
  route that doesn't exist (`POST /api/plugins/install`) without signing in, so
  every install failed with `Method Not Allowed`. It now calls
  `POST /api/plugins/{slug}/install`, signs in first (`NOUSVIZ_SESSION_TOKEN`, or
  an email and password prompt), and explains a missing `plugins.install`
  permission clearly. `cli.py`.
- **Alert Test and builder (B345).** Test no longer fails on every alert,
  and reports the same verdict as the scheduled run. The builder saves
  grouping, period, filters and the database. Alerts can use a date column
  that isn't named `date`.


- **Text and buttons that were hard to read (B340)**, mostly in light mode.
  - **Status text**: the plugin "update available" banner and **Update**
    button, badges, success / warning / error messages and links across
    74 files now use theme colours (`info`, `success`, `warning`,
    `danger`) that reach 4.5 : 1 in every palette. In light mode they were
    as low as 1.1 : 1.
  - **Primary buttons**: white on the light-mode blue was 2.8 : 1; the
    light-mode primary is a darker blue (5.2 : 1). In default dark, primary
    buttons have dark text on the blue, as Sovereign already did. The logo
    keeps its blue.
  - **Grey secondary text**: darker in light mode, lighter in default dark
    (was 3.4 : 1 on cards); faded hints and placeholders are no longer
    faded.
  - **Palettes**: Aurora, Nord, Gruvbox, Solarized and Paper: primary, grey
    text and red buttons adjusted (lightness only) to 4.5 : 1.
  - Red and blue solid buttons use darker shades for their white text.
  - A unit test in CI blocks new low-contrast text classes; the developer
    guide has a "Colours and contrast" section.
- **Plugin syncs failed at startup once a plugin stored many credentials
  (B341).** The SDK stopped reading the credential broker's reply at
  64 KiB (a few hundred accounts in a connector plugin), then retried with
  its already-used token, so the run failed with "broker denied: token
  invalid or expired". The SDK now reads the whole reply (up to 16 MiB),
  waits up to 60 s for the broker to answer, and reports the first error
  instead of retrying with a spent token. No plugin change needed.
- **Credential reads scale to thousands of credentials, with usage
  telemetry instead of a row per read (B342).** A credential read used to
  decrypt every credential the plugin owned and write one audit row for
  each, then return the one value asked for; a plugin with a few thousand
  credentials took seconds per read and filled `credential_audit_log`
  (39 GB on one instance in a night).
  - `get_credential` reads and decrypts only the key asked for, in plugin
    routes and in syncs. New `get_credentials(plugin_id, keys)` (SDK
    0.7.0) fetches several in one round trip.
  - A plugin can opt in to fetching per key in its syncs
    (`sync.credential_fetch: per_key`): its broker token is then valid for
    the whole run (revoked when the run ends, 24 h cap), so a sync can fetch
    each account's credentials when it reaches that account. Every other
    sync, and every hook, keeps the single-use 30-second token. Broker
    requests may name keys (`KEYS`); a request without keys gets the full
    set.
  - The broker token is handed to every plugin subprocess on a private
    pipe instead of in its environment, which any process of the same user
    can read. The SDK reads it on import and closes the pipe.
  - Telemetry: `last_used_at / last_used_by` are kept (written at most once
    a minute per credential); new `credential_usage_daily` counts reads per
    credential, day and accessor; `credential_audit_log` records events and
    one `fetch` row per broker request (run id, keys, scope), not a row per
    credential. A failed telemetry write no longer affects the read.
  - Retention policies `credential_audit_log:reads` (90 days, read rows
    only; lifecycle rows kept) and `credential_usage_daily` (400 days).
  - Migration 080: `credential_usage_daily`; `credential_audit_log.credential_id`
    may be NULL (fetch rows); index for retention.

---

## [1.0.6] — 2026-11-03

### Security

- **`/api/query` no longer runs ClickHouse or MySQL SQL for anonymous
  callers (B338).**
  - **Sign-in required:** a request with `db_engine` `clickhouse` or
    `mysql` and no valid session or API key gets 401 before anything is
    sent to the database. Anonymous Postgres queries (share viewers) are
    unchanged. A shared dashboard on ClickHouse now asks the viewer to
    sign in instead of loading its data.
  - **Same guardrails as Postgres:** write statements are refused, results
    are capped at 10,000 rows, and ClickHouse / MySQL system tables
    (accounts, grants, query history) are blocked. `system.tables`,
    `system.columns` and `system.databases` stay available for schema
    browsing.
  - **Read-only at the database:** ClickHouse queries are sent as GET,
    which ClickHouse always runs read-only; MySQL queries run inside a
    read-only transaction.
  - **No password in URLs:** ClickHouse credentials travel in the
    `X-ClickHouse-User` / `X-ClickHouse-Key` headers, so they no longer
    reach proxy logs or ClickHouse's `system.query_log`.

### Changed

- **Email (SMTP) is optional (P215).**
  - **No more warning:** without SMTP there's no banner and no "1 Warning"
    in the top bar. The Health page lists Email as "Optional · not set
    up", with a link to Settings → Email.
  - **Warns only when email is needed:** an enabled alert notifies by
    email while SMTP isn't set up ("1 alert can't be delivered"), or SMTP
    is set up but the last send failed. `/health/config` gains
    `email_alerts_undeliverable` and `smtp_last_send_failed`. The outcome
    of the last send is kept in `logs/smtp_last_send.json` (no
    credentials).
  - **Setup wizard:** the "Configure email (SMTP)" step is gone.
  - **Alerts:** a new alert defaults to Log only unless email is set up,
    on the Alerts page, the plugin alert widget and the API. Without
    SMTP, Email can't be picked and the page says where to set it up.
    Existing alerts are unchanged.
  - **Closing the banner sticks** across tabs and logins until the
    warnings change. It was only remembered for the browser session.

### Fixed

- **Deleting an alert asks for confirmation (B331).**
  - The trash icon on the Alerts page and in a plugin's alert widget
    deleted the alert at once, permanently.
  - It now asks first, names the alert, and suggests switching it off
    instead. Escape or clicking outside cancels.
  - New shared `ConfirmDialog` component (`components/ui/ConfirmDialog.tsx`)
    for destructive actions.

- **User avatars never show a broken image (B330).**
  - **The cause:** on installs without nginx (the vite dev server), an
    uploaded photo saved correctly but never displayed. Nothing served
    `/uploads/`, so the browser got the app's HTML page instead of the
    image. Wherever a photo URL failed to load, the top bar and Settings →
    Profile showed a broken image.
  - **New `UserAvatar` component:** shows the photo when it loads.
    Otherwise it shows the first letter of the display name (or email),
    in white on a colour fixed per user. With neither, a generic person
    icon. All 12 colours pass WCAG AA with white text.
  - **Serving photos:** the API now serves the avatar folder read-only,
    and vite passes `/uploads` to it.
  - **Access:** only `GET /uploads/avatars/<user id>.<image type>` is
    public, as nginx already serves it in production. nginx installs are
    unchanged.
  - Found and fixed by John Wright.

---

## [1.0.5] — 2026-10-06

### Fixed

- **Wide custom plugin widgets scroll instead of being cut off (B324).** A `type: custom` plugin widget whose root element was a plain `div` wrapping a table wider than the page forced its whole dashboard row out to the table's width. The content pane then clipped the extra columns, and the widget's own `overflow-x-auto` wrapper had nothing to scroll. Dashboard row tracks are now `minmax(0, Nfr)` instead of `Nfr`, so a widget can never widen its row and its scroll wrapper works as written. Column proportions are unchanged. On earlier versions, add `overflow-hidden` to the widget's root element. Reported by Darrell Helyar.
- **Public Repository installs send the repository URL (B325).** On the Install Plugin page, Public Repository mode dropped the URL from the install request, so a public plugin that is not in the official or community registry could not be installed. The URL is now sent in every mode. On earlier versions, use Private (Token) mode with a read-only token. Found and fixed by John Wright.
- **Plugin settings can be saved again after frontend trust is granted (B327).** Granting trust stores a core-owned key next to the plugin's settings. The settings form posted that key back and the server rejected the whole submission as an undeclared key, so from that moment the plugin's settings could not be saved. The settings endpoint no longer returns or accepts core-owned (underscore-prefixed) keys. Sync schedules and frontend trust have their own endpoints and are unaffected. Found and fixed by John Wright.
- **Updating a plugin now installs its `requirements.txt`.** Install has done this since B306; update did not, so an update that added or re-pinned a library shipped code that could not import it, and the failure only appeared later as an ImportError. The update now pip-installs the new requirements after the swap and before the API reload. As with install, a pip failure does not roll the update back: it is written to the plugin event log and reported as `deps_installed: false` in the update response, so the operator can fix the cause and update again.
- **Runtime dependency audit is clean again (B323).** `tailwindcss-animate`, a build-time Tailwind plugin, was listed as a runtime dependency and pulled Tailwind's build toolchain into the runtime audit, where two advisories (nanoid, braces) flagged it. It is now a dev dependency, like Tailwind itself. The built bundle is byte-identical. Both advisories remain visible in the dev-inclusive audit; braces has no patched release yet.

### Added

- **ML Runtime utility plugin.** Installs pinned open-source machine learning libraries — LightGBM 4.7.0, scikit-learn 1.9.1, numpy 2.5.3 — into the NousViz Python environment, so plugins that declare `requires: ml_runtime: true` can train and score models in their sync jobs on the install's own data. The install hook proves the libraries import (including LightGBM's OpenMP runtime) and prints the exact fix when they do not; the health check reports installed versions and drift from the pins. Operators have nothing extra to do on a standard Linux server. Libraries are shared with core and every plugin by design; see `plugins/utilities/ml-runtime/README.md` for the decision and upgrade procedure.

### Changed

- **Pull requests are checked for commits already on `main` (P211).** A pull request whose branch was cut from a rewritten or out-of-date copy of `main` now fails CI with a "rebase first" message instead of duplicating history when merged. `scripts/ci/check-pr-commits.sh` runs the same check locally. Dependabot now raises dependency and security updates as pull requests.

---

## [1.0.4] — 2026-09-14

### Changed

- **NousViz is now MIT licensed (B322).** The core moves from the Sustainable Use License to MIT — one licence for the whole public repository. You may self-host, modify, redistribute, embed, and offer NousViz as a hosted service; the only condition is that the copyright and permission notice stay with the code. The SDK, examples, bundled utility plugins and community plugins were already MIT. The `enterprise/` directory is a git submodule pointing at a private, separately licensed repository (the managed-edition add-on); its source is not in this repository or in any public build, and community installs never load it. README, CONTRIBUTING, DECISIONS, the glossary, the `/openapi.json` licence metadata and the web package manifest now say MIT.

### Fixed

- **Plugin installs: dependency installation is no longer silent, and a new plugin's routes are live without an API restart (B306).** A plugin's `requirements.txt` is pip-installed via `sys.executable` (always the running venv). The install response carries `deps_installed`, and success or failure is written to the plugin event log with the tail of pip's output — closing the silent-pip-failure gap noted in v1.0.3. After an install the API sends SIGHUP to the gunicorn master so sibling workers pick up the new routes; non-gunicorn parents are left alone. Recovered from production, where it had been running uncommitted.
- **`npm audit` high advisory cleared in `apps/web` runtime dependencies (B314).** PostCSS path-traversal (GHSA-r28c-9q8g-f849) and a react-router open-redirect moderate resolved by lockfile bumps within semver. Two moderates remain that need the react-router 7.x major (B316, open).
- **CI TypeScript check is green again.** `apps/web/src/lib/api.test.ts` (shipped in v1.0.2) imported vitest, which was never a dependency; the typecheck job had been red on every public run since v1.0.1 and the test had never executed. vitest + jsdom are now devDependencies with a minimal config, and all 17 tests run.

### Added

- **Edition switch (community by default) and the enterprise boundary (MC-201–MC-205).** `NOUSVIZ_EDITION` is read in one place (`apps/api/src/edition.py`); unset or unknown values mean community, the full self-hosted product. Core exposes four hook seams — user invite, plugin install, SMTP config, feature flag — with community no-op defaults; there is no entitlement logic in core. The managed-edition add-on lives in a private repository mounted as an unfetchable submodule pointer at `enterprise/`; it is imported only when the edition is `managed`, and a missing or broken add-on logs an error and the instance keeps community behaviour. CI now runs a public-build-clean job (no submodule, leak and import guards via `scripts/edition-guards.sh`) alongside the managed build. Self-hosters have nothing to do: leave `NOUSVIZ_EDITION` unset.
- **Entitlement contract schema and DRAFT tier fixtures (MC-001)** under `contracts/`, with schema and fixture tests. Tier numbers are placeholders pending pricing review; versioning is additive-only (see `contracts/README.md`).
- **`CONTRIBUTORS.md`** restores the attribution flattened by the v1.0 squash.
- **`scripts/audit_users.py`** — operator script recovered from production (see its docstring for usage).

---

## [1.0.3] — 2026-07-17

### Fixed

- **Fresh installs now include PyMySQL (`PyMySQL>=1.1.0,<2` in `apps/api/requirements.txt`).** `scripts/setup.sh` — the README server quickstart and the `install.sh` bootstrap both run it — installed only `apps/api/requirements.txt`, which never listed PyMySQL, while `cli.py` setup installed it explicitly. Result: on a setup.sh-installed host, core's own MySQL connection routes (`Test connection`, MySQL queries) and any MySQL-source plugin (e.g. `statsdrone-analytics`) crashed with `ModuleNotFoundError: No module named 'pymysql'`. The floor avoids CVE-2024-36039 (PyMySQL ≤1.0.x). Reported from the field by the StatsDrone plugin author (B309).
- **`install.sh` now checks out the latest release tag instead of tracking `main`.** v1.0.1 and v1.0.2 existed only as tags while `main` sat at v1.0.0, so every fresh clone got two long-fixed 401 bugs. The installer (and its update path) now fetches tags and pins the newest release; `main` is also brought up to the release line as of this release.
- **`VERSION` now reports the actual release.** The file stayed at `1.0.0` through v1.0.1 and v1.0.2, so `/api` health and the FastAPI docs misreported the running version.

### Added

- **B308 — Plugins can persist a credential they capture in-route (`nousviz_sdk.store_credential`, SDK 0.6.8).** Until now the plugin SDK could only *read* credentials (`get_credential`); the only encrypted-write path was core's OAuth redirect callback. Plugins that capture a secret directly in a route handler — e.g. an OAuth access/refresh token from a device / paste-back-code flow the provider can't redirect through core's callback — had nowhere contract-legal to store it. `store_credential(plugin_id, field_name, plaintext, credential_type="oauth2")` closes that gap: it dispatches to a privileged in-process writer the API registers at startup (symmetric to the existing read resolver), reusing the same encrypted-credentials path the operator Settings form uses. Field names may be namespaced (`access_token:<user_id>`) for per-user storage with no schema change. Available only from plugin route handlers (api-process); sync subprocesses raise `CredentialBrokerUnavailable` — they read credentials, they don't mint them.

---

## [1.0.2] — 2026-05-26

### Fixed — defence-in-depth against the v1.0.1 outage pattern

v1.0.1 fixed the one-line bug, but the *reason* a single backend 401 became
a multi-day team-wide outage was that three frontend layers happily amplified
it: `apiFetch` auto-logged-out on any 401, the plugin loader silently swallowed
errors, and the boot splash's timeout fallback dropped the user into a
permanently-broken dashboard. v1.0.2 closes each of those amplifiers.

- **`apiFetch` 401 auto-logout is now scoped to `/api/auth/me` and `/api/auth/me/permissions` only.** Previously, any 401 from any endpoint cleared the session token from `localStorage` and redirected to the login page. That meant a single bug on one endpoint could log out everyone on the platform. Now only the canonical session-check endpoints trigger the logout flow — a 401 from any other endpoint is returned to the caller as a normal response. A legitimately-expired session still gets caught on the next page-load `/api/auth/me` call. New unit test `apps/web/src/lib/api.test.ts` exercises the scoping.
- **The plugin-component loader now retries `/api/plugins` with exponential backoff (3 attempts, <2s total) before giving up.** Previously the loader had a single try-catch that silently `return`ed on any error — failure was indistinguishable from "no trusted plugins exist," and the dashboard fell through to a broken render with no signal that anything was wrong. On terminal failure, the loader now logs to the console and calls `notifyPluginLoaderFailed(reason)` so `AuthGate` can show the user a recoverable error screen instead.
- **New `LoadErrorScreen` replaces the "render anyway" fallback in `AuthGate`.** When the plugin loader hits terminal failure (or the 15-second splash timeout fires with the loader still failed), the user now sees a clear card with the failure reason and a one-click Reload button. The reload re-runs the loader in-app without a full page reload — a transient API hiccup recovers in two clicks instead of cascading into a refresh-and-relogin loop.
- **New `scripts/smoke-test-viewer.sh` exercises the user-visible path end-to-end after every deploy.** Logs in as a configured test-viewer account (`NOUSVIZ_SMOKE_VIEWER_EMAIL` + `_PASSWORD`), then verifies `/api/auth/me`, `/api/auth/me/permissions`, `/api/plugins`, and a plugin dashboard spec all return 2xx as a real viewer. Asserts the `/api/auth/me` response role is `viewer` (defends against accidentally pointing the smoke at an admin account). The v1.0.0 → v1.0.1 outage would have failed this smoke in <5 seconds.

---

## [1.0.1] — 2026-05-26

### Fixed

- **`GET /api/plugins` no longer returns 401 for unauthenticated callers on a public route.** The middleware whitelists `/api/plugins` (share-viewer loader, plugin-frontend-component bootstrap), but the handler bubbled up an `HTTPException(401)` from `get_me()` when applying the B305 per-user plugin allowlist filter, masquerading a public endpoint as auth-required. The handler now tolerates a 401 from `get_me` and returns the unfiltered list — the correct semantics for an unauthenticated caller on a public route. Non-401 `HTTPException`s still propagate. Regression test in `tests/test_list_plugins_public_no_token.py`.

---

## [1.0.0] — 2026-05-18

First public release.

NousViz is a self-hosted, open-source data intelligence platform. Browse any data source through the Data Explorer, build dashboards on top of it, get alerted when the numbers move — all through a plugin ecosystem. Runs natively on Postgres. No Docker required.

### Platform

- **Data Explorer** — Three-level drilldown: Connection → Table → Row. Sort, filter, paginate. Save any view as a dashboard widget. Cross-plugin combine happens inside the Data Explorer authoring flow.
- **Dashboard builder** — Free-form grid with drag-to-resize, inline heading and text edits. Composes plugin-rendered widgets and operator-built widgets on the same canvas. Three rendering modes for operator-built widgets: Table, KPI, Metric.
- **Multi-user accounts** — Per-user email + bcrypt-hashed password, 4-role RBAC (viewer / analyst / admin / superadmin), invite flow with optional SMTP-delivered invitation emails, browser-session and API-key auth methods, step-up auth on sensitive operations.
- **Alerts** — Threshold (drop / rise / absolute) and zero-check alerts on any numeric metric. Email and webhook delivery. Trigger history with operator feedback (useful / neutral / useless).
- **Webhooks** — Inbound URLs for ingest; outbound POST for Slack, Discord, PagerDuty, or any arbitrary endpoint. Typed Slack templates plus generic JSON POST.
- **Annotations** — Tag events across datasets with category, severity, sources, and pinning. Time-range annotations overlay on dashboards. Undo history for every edit.
- **Shared links** — Password-protected public views of any dashboard or widget. Bcrypt-hashed share passwords, optional expiry, access log.
- **AES-256-GCM credential encryption** — Plugin credentials encrypted at rest with the operator-supplied `NOUSVIZ_ENCRYPTION_KEY`. Brokered to plugin subprocesses via single-use tokens — the encryption key never enters a plugin process.
- **MCP server** — AI agents can query installed plugins and connections via FastMCP.

### Plugin ecosystem

- **Plugin marketplace** — Browse, install, update, and uninstall plugins from a built-in marketplace. Three-tier source resolution: official (clones from `github.com/nousviz/plugin-{slug}`), community (third-party manifests with `repository_url`), and private (operator-provided repository URL).
- **Plugin SDK** — `pip install nousviz-sdk` for plugin authors. Stable contract for manifests, hooks, sync scripts, dataport metadata, dashboards, and alerts. Starter template at [`sdk/examples/starter-plugin/`](sdk/examples/starter-plugin/).
- **Plugin manifest** — YAML-declared. Manifest fields cover identity, navigation, dashboards, alerts, datasets, connections, sync schedule, and storage requirements.
- **Per-plugin Postgres role** — Each plugin gets a dedicated `nousviz_plugin_{slug}` Postgres role with permissions scoped to its declared tables. Plugins cannot read other plugins' tables directly; cross-plugin combine happens in the Data Explorer.
- **Plugin install security** — Commit-SHA pinning (no HEAD installs), `repository_url` validated against an SSRF blocklist, rate-limited install endpoint, isolated pip environments, sanitised subprocess environment (no `NOUSVIZ_*` vars leak to plugin code).
- **OAuth callback router** — Core owns the OAuth callback path for plugins that need third-party OAuth (no per-plugin OAuth domain registration).
- **Generated API clients** — Python (`packages/client-py`) and TypeScript (`packages/client-ts`) clients are generated from the OpenAPI spec and shipped in this repo.

### Bundled utility plugins

- **ClickHouse** — Column-oriented analytics database for plugins that need it. Marketplace-installable.
- **MySQL** — Shared MySQL connection for plugins that sync from MySQL sources.
- **Webhooks** — Inbound data ingestion + outbound alert delivery.

### Operator surfaces

- **Native install** — `scripts/setup.sh` provisions Postgres + Node + nginx on macOS / Debian / Ubuntu / RHEL / Fedora / Arch / WSL2. `--server` mode finishes the nginx site end-to-end. `scripts/ssl-setup.sh` adds Let's Encrypt HTTPS once DNS is pointed.
- **Push-deploy** — `scripts/deploy-local.sh` builds the frontend locally and rsyncs to a remote box. For low-RAM servers where the on-server build is OOM-killed.
- **Operator recovery** — `scripts/reset-password.sh` for lost-superadmin recovery when SMTP isn't configured. Writes a new bcrypt hash via parameterized SQL, kills active sessions, audits the reset.
- **Admin CLI** — Web-based terminal for superadmins (user management, health checks, migrations, log tail).
- **SMTP** — Branded email templates for invites, alerts, password resets.
- **Health monitoring** — System health checks with email alerts on state transitions.
- **Dark mode** — Multiple themes including a sovereign dark variant.

### Compatibility and prerequisites

- Python 3.10 – 3.12 (3.13+ not yet supported)
- Node.js 18+
- PostgreSQL 14+ (installed automatically by `scripts/setup.sh`)
- 2 GB RAM recommended for on-server builds

### License

- Core under the [Sustainable Use License](LICENSE) — free to self-host and modify.
- SDK, examples, bundled utility plugins, and community plugins under MIT.

[Unreleased]: https://github.com/nousviz/nousviz-app/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/nousviz/nousviz-app/releases/tag/v1.0.0
