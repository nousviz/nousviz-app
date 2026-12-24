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
| The plugin's author allows AI. A plugin can hide itself, some tables or some columns | The plugin's `ai:` block ([details](plugin-architecture.md#ai-access--the-ai-field)) |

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
| `nousviz_list_dashboards` | The dashboards the person may open, with links, marking the ones an AI made. |
| `nousviz_get_dashboard` | One dashboard's widgets: type, title, SQL and source. |
| `nousviz_create_dashboard` | Saves a new dashboard for the person and returns its link. Apps that draw charts show it in the chat. |
| `nousviz_update_dashboard` | Renames, rewrites or adds widgets to a dashboard an AI made. |
| `nousviz_show_chart` | Shows one KPI, line, bar or stacked bar chart or table in the chat, with a link that opens it in NousViz. Saves no dashboard. |

### Charts in chat

Ask for a chart ("chart paid revenue per day this month") and the AI calls
`nousviz_show_chart`.

- **Apps that draw charts** show it in the conversation: Claude on the web
  and desktop, ChatGPT, VS Code with Copilot, Microsoft 365 Copilot, Goose
  and other apps that support MCP Apps. The chart has a table view, a hover
  readout, **Open in NousViz**, and **Save to a dashboard** where the app
  lets it call NousViz.
- **Dashboards too.** When the AI creates a dashboard, or replaces or adds
  widgets, apps that draw charts show it in the chat at once: KPIs side by
  side, then each chart and table, with **Open in NousViz**. Nobody needs
  to ask for a chart. Other apps get the dashboard's link.
- **Every other app** gets the data as text and a link to the chart in
  NousViz, such as `https://nousviz.example.com/charts/aB3dE5gH7jK`. This
  covers terminal tools (Claude Code, Codex, Gemini CLI) and automation
  tools (n8n, Zapier).
- **A server on a LAN**, such as a NUC, can't be reached by cloud apps, so
  they can't draw its charts. Coding tools on the same network still connect
  and give the link, which opens the chart in NousViz.

Chart links:

- open only for the person the chart was made for, and only while they are
  signed in to NousViz;
- run the SQL again when opened, with that person's current data and
  permissions. The link stores what to draw, never the data;
- last 90 days.

To keep a chart, save it to a dashboard: with the button, or by asking the
AI.

### Dashboards made by AI

- A dashboard can mix KPIs, line, bar and stacked bar charts, tables,
  headings and text, up to 24 widgets. Each widget reads plugin data or one
  MySQL / ClickHouse connection.
- Every widget's SQL is run before the dashboard is saved. If one fails,
  nothing is saved and the AI is told which widget failed, so it can fix it.
- The dashboard belongs to the person, exactly as if they had built it.
  Their role must be allowed to create dashboards, so a viewer's AI can't.
- An AI can change only dashboards that an AI made for the same person. It
  can't change a dashboard a person made, and it can't change an AI-made one
  once someone has saved it in the dashboard builder.
- AI apps can't delete dashboards.
- Widgets run with the permissions of **whoever opens the dashboard**,
  like any other dashboard. A dashboard an AI made shows other people only
  data they could already see.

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
| Widgets per AI dashboard | 24 |
| Rows per chart in chat | 500 drawn; the AI reads the first 30 |
| Chart links | 90 days |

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

Migrations `089_ai_charts.sql` (chart links) and `090_ai_limits.sql`
(limits shared by all API workers) run with the others
(`scripts/update.sh`). Until 090 runs, each worker counts limits on its own.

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
| A chart comes with *"No link this time"* | The chart link couldn't be saved; migration `089_ai_charts.sql` hasn't run. The chart still shows in apps that draw charts. Run the migrations (`scripts/update.sh` does). |
| A chart link says *"Chart not found"* | The link was made for someone else, or is over 90 days old. Ask the AI for the chart again. |
| Plugin data fails with *"…needs to apply migration 088_ai_query_role.sql"* | The `nousviz_ai` role doesn't exist yet. See [Server setup](#server-setup). |

For how this is secured, see [Security Model → AI apps](security-model.md#ai-apps-mcp).
For plugin authors, see [Plugin Architecture → AI access](plugin-architecture.md#ai-access--the-ai-field).
