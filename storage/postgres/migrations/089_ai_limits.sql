-- Migration 089: limits for AI apps shared by every API worker and server.
--
-- ai_rate_counts: calls per key and time window (tool calls per connected
-- app per minute, app registrations per address per day). One row per key
-- and window, counted with an upsert.
-- ai_running_queries: AI queries running now, so one person's apps can't
-- hold more than a few database connections at once. A row whose query
-- ended without removing it (a worker that crashed) stops counting after
-- a minute.
--
-- Both are UNLOGGED: they are counters, and losing them in a database
-- crash only resets them. The daily retention job removes old rows. Safe
-- to re-run.

CREATE UNLOGGED TABLE IF NOT EXISTS ai_rate_counts (
    key          TEXT        NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    n            INTEGER     NOT NULL DEFAULT 0,
    PRIMARY KEY (key, window_start)
);

CREATE UNLOGGED TABLE IF NOT EXISTS ai_running_queries (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    TEXT        NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_running_queries_user ON ai_running_queries (user_id, started_at);

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON ai_rate_counts, ai_running_queries TO nousviz';
    END IF;
END $$;
