-- Migration 086: AI integrations (MCP) — who may connect AI apps, to what,
-- and how they sign in.
--
-- Who and what, on existing tables:
-- * users.ai_access     a superadmin let this person connect AI apps (roles
--                       holding mcp.use always may).
-- * users.ai_plugins    which of their plugins AI may use. Empty = none,
--                       NULL = all of them, including plugins added later.
-- * users.ai_connections  which MySQL / ClickHouse connections they may query
--                       AI may use. Empty = none, NULL = all of them.
-- * api_keys.user_id    an API key that belongs to a person. Such a key works
--                       only for AI apps (/mcp), with that person's AI access;
--                       keys without an owner keep working as before.
--
-- Sign-in with OAuth 2.1 needs its own records; an API key can't hold them:
-- * ai_oauth_clients    AI apps that signed in: a client ID metadata document
--                       URL (CIMD) or a dynamically registered client (DCR).
-- * ai_oauth_grants     one row per connected app: whose it is and what it may
--                       do (scopes). Disconnect = revoke.
-- * ai_oauth_tokens     access and refresh tokens, SHA-256 hashed.
-- * ai_oauth_codes      one-time sign-in codes (PKCE), 5 minutes long.
--
-- Safe to re-run.

ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_access  BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_plugins TEXT[]           DEFAULT '{}';
ALTER TABLE users ADD COLUMN IF NOT EXISTS ai_connections TEXT[]       DEFAULT '{}';

CREATE TABLE IF NOT EXISTS api_keys (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name         TEXT NOT NULL,
    key_prefix   TEXT NOT NULL,
    key_hash     TEXT NOT NULL UNIQUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ,
    revoked_at   TIMESTAMPTZ
);
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id) ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_api_keys_user ON api_keys(user_id) WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS ai_oauth_clients (
    client_id     TEXT        PRIMARY KEY,
    kind          TEXT        NOT NULL CHECK (kind IN ('cimd', 'dcr')),
    name          TEXT        NOT NULL,
    redirect_uris TEXT[]      NOT NULL DEFAULT '{}',
    metadata      JSONB       NOT NULL DEFAULT '{}',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ai_oauth_grants (
    id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id    TEXT        NOT NULL REFERENCES ai_oauth_clients(client_id) ON DELETE CASCADE,
    name         TEXT        NOT NULL,
    scopes       TEXT[]      NOT NULL DEFAULT '{read}',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ,
    revoked_at   TIMESTAMPTZ,
    revoked_by   UUID        REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_oauth_grants_user ON ai_oauth_grants(user_id) WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS ai_oauth_tokens (
    token_hash TEXT        PRIMARY KEY,
    grant_id   UUID        NOT NULL REFERENCES ai_oauth_grants(id) ON DELETE CASCADE,
    kind       TEXT        NOT NULL CHECK (kind IN ('access', 'refresh')),
    prefix     TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ,
    used_at    TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_ai_oauth_tokens_grant ON ai_oauth_tokens(grant_id);

CREATE TABLE IF NOT EXISTS ai_oauth_codes (
    code_hash      TEXT        PRIMARY KEY,
    client_id      TEXT        NOT NULL REFERENCES ai_oauth_clients(client_id) ON DELETE CASCADE,
    user_id        UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    redirect_uri   TEXT        NOT NULL,
    code_challenge TEXT        NOT NULL,
    scopes         TEXT[]      NOT NULL,
    resource       TEXT,
    expires_at     TIMESTAMPTZ NOT NULL,
    used_at        TIMESTAMPTZ
);

-- When this runs as the postgres superuser (scripts/update.sh does), the
-- tables are owned by postgres and the app's database user needs grants.
-- nousviz_query never gets any: these tables hold credentials.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON api_keys, ai_oauth_clients, ai_oauth_grants, '
             || 'ai_oauth_tokens, ai_oauth_codes TO nousviz';
    END IF;
END $$;
