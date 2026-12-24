# Security Model

NousViz's security architecture for self-hosted deployments.

---

## Authentication

NousViz is multi-user only. Each user has their own email, bcrypt-hashed password, role, and session — no shared-password back door.

- Email + bcrypt password authentication
- Session tokens: SHA-256 hashed before storage, raw returned once at login
- Sessions expire after 30 days (configurable via `NOUSVIZ_SESSION_TTL_DAYS`)
- First user on fresh install becomes superadmin via the setup wizard
- Subsequent users join via admin-issued invites (email or manual link)
- Step-up auth for sensitive operations (RBAC matrix edits, impersonation): re-prompts password and grants a 5-minute elevated window
- Plugin routes can require step-up too (`step_up: true` in `plugin.yaml`, B348), and a plugin can declare the sensitive `plugin.<slug>.reveal_secrets` permission for routes that return a stored secret: granted to no role by default (not even admin), session users only, and every successful call writes a `revealed` row to `credential_audit_log`
- Password reset via emailed link (requires SMTP configured) or `scripts/reset-password.sh` for the offline case

### API Keys

- Generated via Settings → Security
- SHA-256 hashed before storage; raw key shown once
- No expiry; revocable from the UI
- A **personal key** belongs to one person and works only for AI apps at
  `/mcp`, only while that person has AI access (see [AI apps](#ai-apps-mcp)).
- A **shared key** (no owner) is created by an admin for integrations and
  works on the API (`X-API-Key`) but not at `/mcp`.

---

## Role-Based Access Control (RBAC)

Four named roles with fixed permission sets:

| Permission | Viewer | Analyst | Admin | Superadmin |
|-----------|:---:|:---:|:---:|:---:|
| Read dashboards, data, alerts | Yes | Yes | Yes | Yes |
| Create/edit alerts, annotations, shares, dashboards | — | Yes | Yes | Yes |
| Upload datasets, trigger plugin sync | — | Yes | Yes | Yes |
| Install/uninstall plugins, manage settings | — | — | Yes | Yes |
| Manage users, invites, roles | — | — | Yes | Yes |
| Promote/demote superadmin | — | — | — | Yes |
| Admin CLI access | — | — | — | Yes |

### Superadmin Invariant

At least one active superadmin must exist at all times. Enforced by both application guards and a PostgreSQL constraint trigger. Cannot be bypassed via the API or direct SQL.

---

## Query API Security

The `/api/query` endpoint accepts SQL for dashboard rendering. It requires a signed-in session or API key for every database engine (B351); it is not a public route.

### Defense Layers

1. **Sign-in required**: the auth middleware answers 401 to anonymous callers, and the handler refuses them as well. Shared dashboards opened without a sign-in show a sign-in message on data panels.

2. **Regex guards (defense-in-depth)**: Blocked keywords (DELETE, INSERT, UPDATE, DROP, etc.) and blocked table patterns. These are secondary to the role-based enforcement.

3. **Row limits**: Maximum 10,000 rows per query.

4. **Statement timeout**: 30 seconds per query.

5. **Search path**: `SET search_path = public` prevents schema-qualified escape attempts.

### What authenticated users can access

SQL typed in NousViz (dashboard widgets, the query page, AI apps) is checked
and run the same way:

- Exactly one statement, starting with SELECT, WITH, VALUES or TABLE, and
  calling none of the functions that switch role or run SQL from a string.
- A READ ONLY transaction as the `nousviz_query` role (`nousviz_ai` for AI
  apps), on its own short-lived connection, with a statement timeout.
- The tables Postgres will actually read are taken from the query plan
  (`EXPLAIN`). Only plugin tables the person may access, data schemas and
  the system catalogs are allowed. Core tables (users, sessions, keys,
  settings) are refused for every role, admins included. So are the
  planner's statistics (`pg_stats`), which hold sample values of every
  table.

---

## Credential Storage

- Plugin API keys and secrets encrypted with AES-256-GCM using `NOUSVIZ_ENCRYPTION_KEY`
- User passwords stored as bcrypt hashes (12 rounds)
- SMTP passwords stored in `.env` (not in the database)
- Session tokens and API keys hashed with SHA-256 before database storage

### Key Rotation

If `NOUSVIZ_ENCRYPTION_KEY` is compromised:

1. Generate a new key
2. Set `NOUSVIZ_ENCRYPTION_KEY_NEW` in `.env`
3. Run the rotation script (re-encrypts all credentials)
4. Replace the old key with the new one
5. Restart the API

---

## Plugin Security (v0.9.0)

### Privilege separation at the database layer (P203)

- Plugin subprocesses connect to Postgres as the `nousviz_plugin` role, not as `nousviz`
- The role has CRUD on the plugin's own declared tables, SELECT on a few core reference tables, and **no access** to: `credentials`, `credential_audit_log`, `users`, `user_accounts`, `user_sessions`, `api_keys`, `deploy_keys`, `plugin_audit_log`, or other plugins' tables
- A malicious plugin running `SELECT * FROM credentials` gets `permission denied for table credentials` from Postgres — this is the OS-level firewall, not plugin-author convention
- Role password is generated per-install by `scripts/setup.sh` (stored in `.env` as `NOUSVIZ_PLUGIN_PASSWORD`)
- Grants are scoped per-plugin at install time based on `databases.postgres.tables` in `plugin.yaml`; revoked at uninstall

### Credential delivery via broker (P208)

- Decrypted plugin credentials never enter subprocess `os.environ` and never appear in `/proc/<pid>/environ`
- The jobs-worker runs a Unix domain socket credential broker (`<repo>/run/creds.sock`, mode 0700) that decrypts credentials in the worker process and delivers them to plugin subprocesses over the socket
- Each subprocess gets a single-use authentication token (32 bytes, 30s TTL) scoped to one plugin id
- A compromised plugin that exfiltrates its token gains nothing: it's already consumed by the time the subprocess has fetched its credentials
- `NOUSVIZ_ENCRYPTION_KEY` exists only in the API and worker processes; never in a plugin subprocess

### Plugin install / sync surface

- Plugin install requires admin role + rate limiting (5 per 5 minutes per IP)
- Install hooks execute bash scripts as the application user — only install plugins from trusted sources
- Plugin sync scripts run as subprocesses with sanitised environment (no `NOUSVIZ_*` env vars except P208's broker identity/context)
- Plugin routes are hot-loaded into the FastAPI process — they share the same Python runtime but connect to Postgres through the scoped role
- 500s from plugin routes land in `app_logs` (source=`plugin_route`) with class + message + traceback tail, so operators see failures without SSH

### Inbound Webhooks

- Webhook ingestion endpoints are public (no auth required)
- Validated by unique slug (URL-safe token)
- Optional HMAC-SHA256 signature verification per endpoint

### Outbound Webhooks

- Endpoints with a secret are signed by one helper,
  `apps/api/src/services/webhook_dispatch.py:sign_headers`
- `X-Webhook-Signature`: hex HMAC-SHA256(secret, body). Body-only, kept for
  back-compat.
- `X-Webhook-Timestamp` + `X-Webhook-Signature-V2`: hex
  HMAC-SHA256(secret, `"{timestamp}." + body`). Consumers use this to reject
  replays; the consumer sets the tolerance window (B346).
- See `plugins/utilities/webhooks/README.md` for verification steps

---

## AI apps (MCP)

AI apps connect to the MCP server at `/mcp` and act as one NousViz person.
See [AI Integrations](ai-integrations.md) for setup and use.

**Signing in**

- OAuth 2.1, with NousViz as its own authorization server. Apps are public
  clients: client metadata documents or dynamic registration, capped at
  500 registrations a day.
- PKCE with S256 is required, and redirect URIs must match a registered one
  exactly.
- Authorization codes last 5 minutes and work once. A code used twice
  revokes what the first use created.
- Access tokens (`nva_…`) last 1 hour. Refresh tokens (`nvr_…`) rotate on
  every use and don't expire; a refresh token used twice revokes the whole
  connection. Only SHA-256 hashes of tokens are stored.
- The consent screen needs a NousViz sign-in. Sessions use a header, not
  cookies, so another site can't approve an app for someone.
- Personal API keys are the alternative for apps that can't sign in.

**What an app may do**

- AI access is off for everyone but superadmins until a superadmin turns
  it on for a person (`mcp.use`, `mcp.manage`). The superadmin also picks
  which plugins and connections that person's AI may use.
- Every request re-reads the person's row: access taken away, a
  deactivated account or a disconnected app stops working on the next call.
- Scopes: `read` (data tools) and `dashboards` (create dashboards, and
  change only the ones an AI made for the same person). Writes also need
  the person's role to allow them. There is no delete.

**Data**

- Plugin SQL runs as the `nousviz_ai` role. It is granted only the tables
  and columns each plugin's `ai:` block allows, so hidden data is refused by
  Postgres itself. The rules of [the query API](#what-authenticated-users-can-access)
  apply too, and AI SQL can't read the system catalogs or data schemas.
- MySQL / ClickHouse SQL is refused if it contains write keywords or names
  system tables. The connection grant is checked again on every call. The
  connection's database user should be read-only.
- 30-second statement timeout, 1,000 rows at most, about 60,000 characters
  per result.

**Abuse and audit**

- 60 tool calls a minute per connected app, counted in each worker
  (`NOUSVIZ_MCP_CALLS_PER_MINUTE`).
- Browser requests whose `Origin` is neither NousViz's own address nor in
  `CORS_ORIGINS` are refused (DNS rebinding).
- Every tool call, connect, disconnect and change to AI access is in System
  → Logs (source `ai`), with the SQL.

**Known limits**

- Over plain http, tokens and API keys cross the network unencrypted. Use
  https.
- Refresh tokens and API keys don't expire. Disconnect apps and revoke keys
  that are no longer used.
- Text in synced data, such as emails or CRM notes, can carry instructions
  aimed at the AI (prompt injection). Inside NousViz, the most such text can
  do is make the AI read what the person may already read, or create
  dashboards for them. What the AI app does with its other tools is outside
  NousViz's control. Hide such columns with the plugin's `ai:` block.

---

## Network Security

- HTTPS via Let's Encrypt (configured with `scripts/ssl-setup.sh`)
- Nginx reverse proxy with security headers (X-Frame-Options, X-Content-Type-Options, Referrer-Policy)
- API responses include no-cache headers to prevent stale data
- CORS restricted to configured origins
