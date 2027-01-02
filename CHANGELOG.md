# Changelog

All notable changes to NousViz will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). NousViz adheres to [Semantic Versioning](https://semver.org/) — `MAJOR.MINOR.PATCH`.

## [Unreleased]

### Changed

- **The shell is arranged by how often you use each part.** Nothing new,
  the same items placed better.
  - Sidebar footer: one row of icons with tooltips (a column when the
    sidebar is minimized): Settings, Marketplace (moved from the old
    Plugins section), Shared links (moved from the Data section; a dot when links
    are active), short/full numbers (1.2M or
    1,234,567, the setting that was only in Settings), light/dark, and
    Minimize.
  - The light/dark switch goes back to the last palette you used in that
    mode: Nord → Light → Dark lands on Nord again, not on Sovereign. The
    Light and Dark buttons in Settings do the same, and Ctrl/Cmd+K offers
    "Switch to light/dark theme".
  - Sidebar order: Dashboards, Your Plugins (ending with Installed, the
    page that manages them), Data, then Utilities and System. The Plugins
    section is gone: Marketplace is in the footer, Installed in Your
    Plugins. The Resources section is gone: Docs,
    API reference and Admin CLI are in the new Help menu (?) in the top
    bar, with NousViz on GitHub (moved there from the account menu) and the
    version. "Install Plugin" left the sidebar; Installed and Marketplace
    have an "Install from Git" button.
  - Top bar: Share sits next to the page title and shows only on plugin
    pages, instead of a greyed-out icon elsewhere. On the right: Notes,
    Search, Help, System status and Account.
  - The Help, System status and account menus close on Escape or a click
    outside.
- **Home is reordered around what you need today.** It used to open with
  one large banner per late sync and a grid of system checks.
  - Needs attention: one list of late syncs, alerts that fired in the
    last 24 hours and shared links about to expire, each with a link to
    deal with it; a single green line when there is nothing.
  - Jump back in: the six pages you opened most recently, by their own
    names (four on a phone). The first time, each plugin's first page.
    Pages of an uninstalled plugin or a deleted dashboard drop out.
  - Your data: each plugin's rows, tables and last sync, with a green or
    amber dot (amber after 8 hours, the same rule as the late-sync warning).
  - Dashboards (new on Home) and Alerts side by side.
  - Instance, for admins only: the system checks in one line, with recent
    activity behind a toggle. The full checks grid and the tiles counting
    annotations and shared links are gone from Home; the top-bar status
    button, System Health and the sidebar cover them.
  - Viewers, who can't open Jobs, get "Open plugin" on a late sync instead
    of "Sync jobs".
- **Search (Ctrl/Cmd+K) does things and remembers where you were.**
  - Recent: opening the search shows the last five pages you visited,
    named the way you know them (a dashboard's own name, a plugin tab like
    "Brands · Casino Complaints"). Kept in this browser, per user.
  - Actions: type what to do and press Enter. Create a dashboard, Create an
    alert and Add an annotation open their form straight away; Invite a
    user puts the cursor in the invite field; Add a note to this page opens
    the notes panel; Copy link to this page copies the address (and says
    that people need a NousViz account to open it; Share is for outsiders).
    Add a database connection and Install a plugin go to their pages.
    Each action shows only to people allowed to do it.
- **Top-bar buttons say what they do.** Hovering an icon in the top bar
  shows a short label after a moment (keyboard focus shows it at once):
  Notes on this page, Share this page, System status, Account. These
  replace the browser's slow native tooltips, and the Share icon on pages
  that can't be shared now says "Sharing works on plugin pages".
  - The GitHub link moved from the top bar into the account menu ("NousViz
    on GitHub"), which also makes it reachable on phones.
  - The search shortcut shows Ctrl K on Windows and Linux (⌘K on a Mac).
  - Icon-only buttons have screen-reader labels, including the phone menu
    button.

- **Empty pages say what goes there and how to fill them.** Lists that
  have nothing in them now show the same panel everywhere: an icon, a
  line on what the page is for, and a button for the next step.
  - Home: the Alerts, Data Changes and Recent Activity cards were a grey
    line of text; they now offer "Set up an alert" and "Installed plugins".
  - Shared Links explains that links are made with the Share button on a
    plugin page, and links to Installed plugins. Datasets with no plugins
    installed links to the Marketplace.
  - "Nothing yet" and "nothing matches" are now told apart. A search or
    filter that matches nothing on Alerts, Annotations, Datasets, the Data
    Explorer or the Marketplace says so and offers Clear filters / Clear
    search. Before, a filtered Alerts list went blank, and a filtered
    Annotations list said "No annotations yet".
  - Dashboards, Alerts and Annotations keep their wording on the shared
    `EmptyState` component.

- **In-app confirmations and notifications instead of browser pop-ups.**
  The 14 grey "localhost says…" boxes (deleting a connection, webhook,
  deploy key, revoking a shared link or grant, deactivating a user,
  changing a built-in role's permission, …) are now the app's own dialog,
  and actions report back with a short notification in the corner.
  - The dialog names what it acts on ("Demo data" will be deleted) and has
    a red button for deletes and revokes. Those dialogs open on Cancel, so
    a stray Enter can't delete anything; Escape or a click outside cancels.
  - Notifications: "Connection deleted", "Link revoked", "Role changed", or
    the server's own reason when an action fails ("Couldn't delete the
    connection: Connection is used by 2 dashboards."). Success closes after
    4s, errors after 7s; hovering keeps one open.
  - Before, several of these actions reported nothing, and some carried on
    as if a failed request had worked (deleting a connection, a deploy key,
    a webhook or a dashboard). They check the answer now.
  - Deleting a page note and revoking a user invite now ask first; they
    used to act on one click. The Dashboards delete dialog is the shared
    one (it gained Escape to cancel).
  - New: `useConfirm()` (components/ui/ConfirmProvider), `useToast()`
    (components/ui/Toast) and `apiErrorMessage()` (lib/apiError). A guard
    test, `no-browser-popups.test.ts`, keeps confirm(), alert() and prompt()
    out of the app.

- **UI refresh, phase 2: a sharper, more consistent look across the app.**
  - New shared components in `components/ui/`: Button (primary, secondary,
    ghost, danger), Badge, Card, PageHeader and EmptyState. The Installed
    plugins page is rebuilt on them: one list with clear rows, quieter badges
    in sentence case ("Custom UI" instead of a green "FRONTEND TRUSTED" on
    most rows), consistent buttons, and a matching loading skeleton and empty
    state.
  - One typeface, Inter, in every theme. Before, the default theme used
    Manrope and Inter and the others Instrument Sans; those two fonts are no
    longer loaded.
  - Each plugin shows the icon its manifest names (a plug when it names
    none), drawn like every other menu icon in the theme's text colour.
    Before, every plugin showed the same box or puzzle icon: manifests write
    icon names in kebab-case (`bar-chart-2`), which the app didn't
    recognise. Both spellings work now, and a test checks that every bundled
    plugin's icons are known.
  - Sidebar: plugin names stay on one line with the full name on hover, the
    sidebar is 16px wider (240px), and Settings and Minimize are easier to
    see.
  - Every page: the smallest text (8-10px, about 370 places) is now 11px;
    status colours come from the theme (`bg-danger/10`, `border-warning/30`,
    ...) instead of about 515 fixed shades, so every palette restyles them;
    corners use two sizes (8px for controls, 10px for cards, down from
    10-16px); monospace is kept for code, ids, versions and numbers, and
    dropped from labels, badges and status words.
  - API status codes such as `not_configured` read as words ("Not
    configured").
  - Charts: gridlines and axis labels use theme colours, so they show in
    light mode (they were white at 5% opacity), and date axes read "Dec 7"
    instead of "2026-12-07T00:00:00+00:00".
  - Dashboards on phones: number tiles sit two per row and other widgets
    stack full width, in both row-based and builder-made dashboards. Before,
    four tiles squeezed into one row and values were cut off.
  - New guard test `status-colour-guard.test.ts` keeps fixed status shades
    out of the app, alongside the existing contrast guard.
  - Plugin screens keep the styles the app used to ship. A plugin installed
    after the last `setup.sh` / `update.sh` build only gets the CSS classes
    the app itself uses, and the app no longer uses fixed shades such as
    `bg-red-500/15`. `tailwind.plugin-compat.ts` lists the 94 classes the app
    had before (fixed status shades, 8-10px text, retired corner sizes) and
    the build always includes them (+0.8 kB compressed CSS). No plugin
    changes needed.
  - The rest of the app moved onto the shared pieces:
    - About 165 action buttons and links in 53 files use the shared Button
      styles (primary, secondary, ghost, danger; new `lg` size for page
      actions), so the same action looks the same on every page.
    - New shared text field, `components/ui/Input.tsx`: about 145 inputs,
      selects and text areas in 41 files share one height scale, border and
      focus ring.
    - Alerts, Annotations, Connections, Data, Datasets, Home, Dashboards,
      Install Plugin and Shared Links use the shared page header
      (description on the left, actions on the right). Dashboards and
      Install Plugin no longer show their title twice.
    - About 30 static status pills use the shared Badge.
    - Marketplace cards show each plugin's own icon, like the sidebar.
    - Every page body uses the same 24px gap between sections.
  - Keyboard focus: every link, button, tab and field shows the same
    outline when reached with Tab.
- **Faster first load: pages download only when opened.** The app's main
  file drops from 531 kB to 123 kB compressed (1.97 MB to 400 kB). Before,
  every visit downloaded every page, the charts library and the docs'
  code highlighter. Now a visit downloads the app frame (sign-in, sidebar,
  top bar) plus the page being opened: Home and most pages come to
  121-175 kB; pages with charts, and Docs, 225-300 kB. Pages open later reuse
  what is already downloaded, and nginx already caches these files for a
  year (`/assets/`) while never caching `index.html`.
  - The sidebar and top bar stay on screen while a page loads; if loading
    takes over 200ms, the page area shows a skeleton.
  - The setup wizard and the SSL setup dialog load only when opened.
  - A tab left open across an update: the old page files are gone, so the
    next page it opens would fail. It now reloads once onto the new
    version instead. If a file is really missing, it shows the usual error
    after one reload, never a reload loop.
  - No plugin changes needed: plugin screens get React and the host
    helpers from `window.NousViz`, which the app frame still publishes at
    start.
### Added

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

### Changed

- **Licence lists corrected.** psycopg2 is listed as LGPL-3.0-or-later (with
  exceptions), not BSD, with the libraries its wheel bundles. The four fonts
  (SIL Open Font License 1.1), the ClickHouse server and the missing direct
  dependencies are listed. A test fails when a direct dependency is not in
  `NOTICE`. (D15, D18)
- **The `nousviz-client` and `@nousviz/client` packages include the MIT
  licence text** from their next release. (D18)

### Removed

- Cloudflare, Plausible and Google Search Console logo files that nothing
  used. (D18)

### Fixed

- **System status: the re-check button re-checks.** The refresh icon in
  the System Status panel closed the panel instead of checking again. It
  now runs the checks straight away (the icon spins while it does) and
  keeps the panel open. Escape also closes the panel now.
- **Deleting an annotation asks first.** The first click on a live
  annotation's trash icon armed the delete with no visible change, so the
  second click seemed to delete at once. It now opens the confirm dialog,
  which says the annotation moves to the archive (archived ones say they
  are deleted for good). Revoking an API key in Settings uses the same
  dialog instead of "click again to confirm".

- **Some pages kept the loading screen up for 3 seconds.** The Health,
  Resources, Jobs and Logs tabs, Admin CLI, Analytics, API reference, Docs,
  Build a plugin, Install Plugin and plugin details never told the loading
  screen they were ready, so it waited for its 3-second fallback. They do
  now.
- **An annotation with a category the app doesn't list showed an empty
  pill.** It shows the category's name now ("Release").

- **Sidebar hover and selected highlight never showed.** Classes such as
  `hover:bg-[hsl(var(--sidebar-accent))/0.5]` compile to invalid CSS, which
  the browser drops. They use `bg-sidebar-accent/50` now, and a guard test
  rejects the broken form.
- **Plugin action buttons showed no icon.** The lookup treated lucide icons
  as functions, but they are objects, so it never matched. It now uses the
  shared plugin icon list. That also stops the app bundling every lucide
  icon: the app's main file drops from 660 kB to 533 kB compressed
  (2.73 MB to 2.00 MB).

- **UI quick fixes: no more blank pages, dead search results or wrong titles.**
  - An address that matches no page (an old bookmark, the removed Fusions
    page, a typo) now shows "Page not found" with links to Home and search,
    instead of a blank page. An unknown tab on a plugin page opens the
    plugin's first tab.
  - Search (Ctrl/Cmd+K) lists every current page, from one list in
    `lib/navigation.ts`; it had offered the removed Fusions page and missed
    Dashboards, Data Explorer, Shared Links and the System pages. Pages that
    need a permission are listed only for users who hold it.
  - Search opened a blank page for every plugin and plugin dashboard: it
    linked to `/plugin/{id}/dashboards...`, which the plugin page does not
    route. It now opens the plugin, or the dashboard, directly.
  - The top bar names every page correctly: Data Explorer showed "NousViz",
    and plugin pages showed the plugin's id instead of its name.
  - In search, the arrow keys keep the highlighted result in view (the list
    did not scroll, and with the mouse resting over the list, the row that
    scrolled under the pointer took the highlight and pulled the list back
    up), and Enter opens the highlighted result: the list is
    drawn grouped by section, but the keys followed a different order, so
    Enter could open another result than the one highlighted.
  - The Marketplace title no longer appears twice.
  - The browser tab names the page, e.g. "Alerts · NousViz", instead of the
    same title on every page, so open tabs can be told apart. New share
    links take this title, so they are named after the page they share.
  - The Installed plugins page is readable on a phone: each plugin's actions
    move to their own row.
  - Tests in `lib/navigation.test.ts` check the page list against the router
    and the sidebar, so they cannot drift apart again.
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
