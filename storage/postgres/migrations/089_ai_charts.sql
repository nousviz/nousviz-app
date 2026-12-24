-- Migration 089: ai_charts — charts an AI app showed a person (MCP tool
-- nousviz_show_chart). Each row backs a short link, <base>/charts/<id>, that
-- opens the chart in NousViz: the way to see it from apps that can't draw
-- charts, or that can't reach this server.
--
-- spec holds what to draw: title, type, SQL, the connection it runs on, axes
-- and format. Opening the link runs the SQL again as the person viewing it,
-- with their own permissions; only the chart's owner may open it. No data is
-- stored here. Rows older than 90 days are removed by the daily retention
-- job, and when the owner makes a new chart. Safe to re-run.

CREATE TABLE IF NOT EXISTS ai_charts (
    id          TEXT        PRIMARY KEY,
    user_id     UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_name TEXT,
    spec        JSONB       NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_charts_user_created ON ai_charts (user_id, created_at);

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON ai_charts TO nousviz';
    END IF;
END $$;
