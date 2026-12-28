# AI Integrations (MCP)

NousViz has a built-in MCP server at `<your NousViz address>/mcp`. AI apps
that speak the Model Context Protocol connect to it. Examples are Claude,
ChatGPT, Claude Code, Cursor, VS Code, Codex, Gemini CLI, Windsurf, n8n,
Zapier and your own agents. Through it, an AI app can answer questions from
your NousViz data, compare periods and build dashboards for you.

An AI app always acts **as one NousViz person**. It never sees more than
that person can see, and usually less, because a superadmin chooses which
plugins and connections each person's AI may use.

---

## Quick start

1. **Superadmin:** open **System → Users** and click **AI** on a person's
   row. Turn AI access on, then pick the plugins and MySQL / ClickHouse
   connections their AI may use. Pick yours too: a superadmin has AI access
   through their role, but their AI sees no plugins until some are picked.
2. **That person:** open **Settings → AI integrations**, choose their app
   and follow its steps. For Claude Code, run:

   ```bash
   claude mcp add --transport http nousviz https://nousviz.example.com/mcp
   ```

   Then start `claude`, type `/mcp`, choose **nousviz** and sign in.
3. NousViz shows a **consent screen** naming the app and what it will be
   able to do. Click **Allow**.
4. Ask the app something, for example *"compare HubSpot deals won this
   month with last month"*.

---

## Who can use AI

An AI app acting for a person can read a plugin only when **all** of these
are true:

| Rule | Where it is set |
|------|-----------------|
| The person has AI access: their role holds `mcp.use` (superadmin by default), or a superadmin turned it on for them | System → Users → AI |
| The plugin is one of those picked for that person's AI. "All" includes plugins installed later; nothing picked means none | System → Users → AI |
| The person may use the plugin themselves | Their role and plugin access |
| The plugin allows AI: its `plugin.yaml` says `ai: allowed: true`. Without that it is never offered. It can also hide some tables or columns | The plugin's `ai:` block ([details](plugin-architecture.md#ai-access--the-ai-field)) |

MySQL and ClickHouse connections work the same way. The person must be
allowed to query the connection (admins always can; others need a grant on
the **Connections** page), and the connection must be picked for their AI.

Changes take effect on the app's next request. Turning AI access off for
someone disconnects their apps, and their API keys stop working for AI at
once.

Two permissions control this, and both are superadmin-only by default.
Change them on **System → Permissions**:

- `mcp.use`: connect AI apps, within your own access.
- `mcp.manage`: turn AI on for people, choose what their AI may use, and
  disconnect anyone's AI apps.

---

## Connecting an app

**Settings → AI integrations** lists each app with its own steps:
- one-click buttons for Cursor and VS Code;
- links to the connector settings of Claude and ChatGPT;
- commands for Claude Code and Codex;
- a **Custom** tab for your own agents, with a config for any MCP client
  and ready-to-run Python, TypeScript and curl examples.

There are two ways to sign in:

| Way | How it works | Use it for |
|-----|--------------|------------|
| **Sign in with NousViz** (OAuth) | The app opens NousViz in your browser, you approve it on the consent screen, and the app receives its own tokens. | Every app that supports it. This is the default. |
| **API key** | Create a personal key in **Settings → Security** and give it to the app as a bearer token (`Authorization: Bearer nv_…`). The same key works in every AI app. | Apps that can't sign in, automation (n8n, scripts), and servers without https. |

A personal API key works only for AI apps at `/mcp`, and only while its
owner has AI access. It can't be used for the rest of the NousViz API.
When you create it, choose how long it lasts: 30 days, 90 days, a year or
never.

A signed-in app stays connected until it is disconnected. A server can cap
how long connections and keys last with `NOUSVIZ_AI_CONNECTION_MAX_DAYS`
and `NOUSVIZ_API_KEY_MAX_DAYS`; the AI integrations page shows when each
expires. After that, connect the app again or make a new key.

### Which apps can reach your server

Some apps connect **from the internet**, from their maker's cloud: Claude
and ChatGPT on the web, Zapier and n8n cloud. They need your NousViz server
on a **public https address**.

Coding tools such as Claude Code, Cursor, VS Code, Codex, Gemini CLI and
Windsurf connect **from your own computer**. They work with any server your
computer can reach, including a server on your LAN over plain http (use an
API key there).

The AI integrations page detects which case your server is in and says so.

### Disconnecting

**Settings → AI integrations** lists the apps you have signed in to, each
with **Disconnect**. Its tokens stop working at once. To revoke an API key,
use **Settings → Security**.

To change what an app may do, disconnect it and connect again. This is also
needed for apps connected before AI dashboards were added: they can only
read until they reconnect.

---

## What an AI app can do

| Tool | What it does |
|------|--------------|
| `nousviz_whoami` | Which NousViz person the connection acts for, and which plugins and connections it may use. |
| `nousviz_list_tables` | The plugin tables this AI may read, with each dataset's label, grain and row count; or a connection's tables. |
| `nousviz_describe_table` | Columns and types, the plugin's notes on how to read the table (rows to leave out, freshness), and a few sample rows. |
| `nousviz_query` | One SELECT on plugin data or on a MySQL / ClickHouse connection. 100 rows by default, 1,000 at most. |
| `nousviz_compare` | Metrics between two date ranges, in total or per group, with the change and % change, in one query on any engine. |
| `nousviz_list_dashboards` | The dashboards the person may open, with links, whether they may edit each, and which an AI made. |
| `nousviz_get_dashboard` | One dashboard's widgets, numbered: type, title, SQL and source. |
| `nousviz_create_dashboard` | Saves a new dashboard for the person and returns its link. Apps that draw charts show it in the chat. |
| `nousviz_update_dashboard` | Renames a dashboard the person may edit, adds widgets or changes them. Removing widgets: superadmins only. |
| `nousviz_delete_dashboard` | Deletes a dashboard. Superadmins only. |
| `nousviz_show_chart` | Shows one KPI, line, bar or stacked bar chart or table in the chat, in apps that draw charts. Saves no dashboard. |

### Charts in chat

Apps say when they connect whether they can draw charts, and NousViz tells
the AI what to do in each case.

- **Apps that draw charts** (Claude on the web and desktop, ChatGPT, VS Code
  with Copilot, Microsoft 365 Copilot, Goose and other apps that support MCP
  Apps): the AI shows a chart **without being asked** whenever the answer is
  chart-shaped. Examples: new players or deposits per day, this month
  against last, a breakdown by country, a headline figure. It doesn't chart
  lookups, single facts, or every reply. Asking ("chart revenue per week")
  works too. The chart has a table view, a hover readout and **Save to a
  dashboard**.
- **Dashboards too.** When the AI creates a dashboard, or replaces or adds
  widgets, apps that draw charts show it in the chat at once: KPIs side by
  side, then each chart and table, with **Open in NousViz**.
- **Every other app** (Claude Code, Codex, Gemini CLI, n8n, Zapier): the AI
  answers in words, with a short table where it helps, and draws nothing.
- **A server on a LAN**, such as a NUC, can't be reached by cloud apps, so
  they can't draw its charts. Apps on the same network, such as VS Code,
  still can.

**Links.** Only dashboards have a page in NousViz, so the AI gives a link
only when it creates or changes a dashboard. A chart in chat has no link and
no **Open in NousViz** button, and nothing of it is saved.

**Save to a dashboard** on a chart asks where:

- **A new dashboard**: type a name (the chart's title to start with), then
  Create;
- **An existing dashboard**: pick one from the dashboards the person may
  edit, then Add. The chart goes below the dashboard's other widgets.

The chat then says where it was saved, with a link to that dashboard.
Asking the AI ("add that to the Deposits dashboard") does the same.

### Dashboards made by AI

- A dashboard can mix KPIs, line, bar and stacked bar charts, tables,
  headings and text, up to 24 widgets. Each widget reads plugin data or one
  MySQL / ClickHouse connection.
- Every widget's SQL is run before the dashboard is saved. If one fails,
  nothing is saved and the AI is told which widget failed, so it can fix it.
- It shows **Made by** and the app's name, on the dashboard and its card.
- **Date filter.** Ask for a dashboard "for the last 7 days" or "where I
  can change the period", and the AI filters dated widgets with
  `{{date_from}}` and `{{date_to}}`. The dashboard then has a period picker
  above its widgets: last 7, 30 or 90 days, last 12 months, or any two
  days. The picked period is in the page's address, so a link opens on it.
  The AI chooses which period it opens on (30 days unless asked), and can
  change that or remove the picker later. Widgets without the placeholders
  show what their SQL says, whatever period is picked.
- The dashboard belongs to the person, exactly as if they had built it.
  Their role must be allowed to create dashboards, so a viewer's AI can't.
- Who sees it: the same people as a dashboard made in the builder. While
  the default policy for dashboards is `allow` (the default, shown on a
  dashboard's **Access** tab), everyone whose role can view dashboards sees
  it in **Dashboards**. Under `deny`, only the person and those it's shared
  with.
- Widgets run with the permissions of **whoever opens the dashboard**,
  like any other dashboard. A dashboard an AI made shows other people only
  data they could already see.

### Changing and deleting dashboards through AI

| Who | Can ask the AI to |
|-----|-------------------|
| Anyone whose role can create dashboards (analyst, admin, superadmin) | Create dashboards; rename, add widgets to or change widgets of any dashboard they may edit in NousViz, whoever made it |
| Superadmins only | Also remove widgets, replace all of a dashboard's widgets, or delete a dashboard |
| Viewers | Nothing: they can only read |

- These rules are for AI apps only. In the web app, everyone keeps the
  rights their role gives them.
- If someone saves the dashboard in the builder while the AI is changing
  it, the AI's change is refused, so nobody's work is overwritten. The AI
  reads the dashboard again and retries. The other way round, the builder
  says so when the dashboard was saved since it was opened, and offers
  **Reload** or **Save anyway**.
- Apps mark changing and deleting as destructive, and usually ask before
  doing it. Every change shows in **System → Logs**.
- Before the AI deletes a dashboard, or changes or removes its widgets,
  NousViz keeps a copy of the dashboard as it was in the Activity log
  (category `ai`), so an admin can rebuild it. Deleting a dashboard also
  removes its sharing grants.

### What an AI app can't do

- Change, delete or add data. All SQL runs read-only.
- Read NousViz's own tables (users, passwords, keys, settings), system
  catalogs, or anything a plugin's `ai:` block hides.
- Act as an admin, manage users or change settings.
- See plugins or connections that weren't picked for the person's AI.

---

## Seeing what AI apps did

Every tool call is written to **System → Logs**. Choose the source **ai**.

- Each entry shows the app, the tool, the dashboard or table, the rows
  returned and the time. The details hold the SQL.
- A refused or failed call shows as a warning, with the reason.
- The same source also records AI apps connecting and disconnecting, and
  changes to someone's AI access.

---

## Limits

| Limit | Value |
|-------|-------|
| Tool calls per connected app | 60 a minute (`NOUSVIZ_MCP_CALLS_PER_MINUTE`), counted across all API workers |
| Queries running at once per person | 3 (`NOUSVIZ_MCP_CONCURRENT_QUERIES`) |
| Failed sign-ins per address | 30 a minute, then 429 for a minute |
| App registrations | 20 a day per address, 500 a day in all |
| Rows per query | 100 by default, 1,000 at most |
| Rows per comparison | 20 groups by default, 200 at most |
| Query time | 30 seconds |
| Result size | About 60,000 characters. Text over 500 characters in a cell is cut, with a note saying what was left out |
| Widgets per dashboard, when the AI adds them | 24 |
| Checking a dashboard's widgets before saving | 2 minutes in all; past that nothing is saved |
| New dashboards per person per day | 50 (`NOUSVIZ_MCP_DASHBOARDS_PER_DAY`) |
| Dashboards per list | The 200 most recently changed; the AI can search by name |
| Request size | 2 MB |
| Rows per chart in chat | 500 drawn; the AI reads the first 30 |

---

## Server setup

The MCP server is part of NousViz core and is on by default. **Nobody can
use it** until a superadmin turns AI on for them.

| Setting (`.env`) | Default | Meaning |
|------------------|---------|---------|
| `NOUSVIZ_MCP` | `on` | `off` removes the MCP server entirely. |
| `NOUSVIZ_BASE_URL` | first non-localhost `CORS_ORIGINS` entry | The address AI apps use: `NOUSVIZ_BASE_URL/mcp`. Set it to the public https address if Claude or ChatGPT should connect. |
| `NOUSVIZ_MCP_CALLS_PER_MINUTE` | `60` | Tool calls each connected app may make per minute. |
| `NOUSVIZ_MCP_CONCURRENT_QUERIES` | `3` | AI queries one person's apps may run at the same time. |
| `NOUSVIZ_MCP_DASHBOARDS_PER_DAY` | `50` | New dashboards one person's AI apps may create a day. |
| `NOUSVIZ_MCP_THREADS` | `8` | Threads per API worker for AI tool calls. They are kept apart from the rest of the API, so slow AI queries never hold it up. |

Migration `089_ai_limits.sql` (limits shared by all API workers) runs with
the others (`scripts/update.sh`). Until it runs, each worker counts limits
on its own.

The nginx configs in `infra/` limit requests per address to `/mcp` and the
OAuth endpoints. After an update, copy the config to nginx again (see the
top of `infra/nginx.conf`) and reload nginx.

### The `nousviz_ai` database role

AI SQL on plugin data runs as its own Postgres role, `nousviz_ai`.
- NousViz grants it each plugin's tables when the server starts, and on
  every plugin install or update.
- It leaves out whatever the plugin's `ai:` block hides. A hidden column
  gets no grant, so Postgres refuses any query that touches it, however the
  query is written.

The role is created by migration `088_ai_query_role.sql`, which must run as
the Postgres superuser.
- `scripts/setup.sh` and `scripts/update.sh` do this for you.
- To run it by hand:

  ```bash
  sudo -u postgres psql -d nousviz -f storage/postgres/migrations/088_ai_query_role.sql
  ```

  Then restart the API so it grants the plugin tables.

### MySQL and ClickHouse connections

The AI uses the database user saved in the connection. Make that user
**read-only** (SELECT only). NousViz refuses write commands and system tables
too, but that is a second layer, not a replacement for a read-only user.

### https

Over plain http, tokens and API keys cross the network unencrypted. Use
https wherever anyone else can watch the network. NousViz can set up Let's
Encrypt for servers with a public domain (`scripts/ssl-setup.sh`).

---

## Troubleshooting

| What you see | Why, and what to do |
|--------------|---------------------|
| The app says the NousViz server is unreachable | The app can't reach your address. Cloud apps (Claude, ChatGPT) need public https. For a LAN server, use a coding tool on the same network. |
| *"You don't have AI access"* on the consent screen | A superadmin hasn't turned AI on for you, in System → Users → AI. |
| The AI finds no tables | No plugins or connections are picked for your AI, in System → Users → AI. |
| *"…connect it again"* when creating a dashboard | The app was connected before AI dashboards were added. Disconnect it and connect again. |
| *"This person's NousViz role can't create or edit dashboards"* | Viewers can't create dashboards, with or without AI. |
| *"permission denied for table …"* | The table or a column is hidden from AI by the plugin, or the plugin isn't picked for you. `nousviz_describe_table` lists what is visible. |
| *"AI apps may change only dashboards they made…"* | The dashboard was made by a person, or someone saved it in the builder. Ask for a new dashboard instead. |
| *"Too many tool calls…"* | More than 60 tool calls in a minute from one app. Wait a minute. |
| *"This person already has 3 AI queries running"* | Several apps or chats are querying at once. Wait for one to finish; queries that aggregate in SQL finish sooner. |
| *"The table function url() isn't accepted"* (or `file()`, `remote()`, `s3()`…) | ClickHouse SQL may read only the connection's tables. Table functions that reach other servers or files are refused. |
| *"SETTINGS clauses aren't accepted"* | NousViz sets the row and time limits on ClickHouse queries; a query can't change them. |
| HTTP 429 from `/mcp` | Too many failed sign-ins from the address, or too many requests per second. Wait a minute. |
| *"Only a superadmin can remove widgets"* (or *delete a dashboard*) | Removing widgets and deleting dashboards through AI is for superadmins. Do it in NousViz itself. |
| *"may open this dashboard but not edit it"* | The person can see the dashboard but has no edit rights on it. Ask its owner or an admin to share it with edit rights. |
| Charts never show, even in VS Code or Claude Desktop | The app didn't say it can draw charts when it connected, so the AI was told to answer in words. Update the app, then remove and add NousViz again. |
| A plugin isn't offered in the AI dialog, or AI can't see it | Its `plugin.yaml` doesn't say `ai: allowed: true`, or the block has a mistake (System → Logs, source `ai`). |
| Plugin data fails with *"…needs to apply migration 088_ai_query_role.sql"* | The `nousviz_ai` role doesn't exist yet. See [Server setup](#server-setup). |

For how this is secured, see [Security Model → AI apps](security-model.md#ai-apps-mcp).
For plugin authors, see [Plugin Architecture → AI access](plugin-architecture.md#ai-access--the-ai-field).
