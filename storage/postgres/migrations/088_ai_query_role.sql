-- B359: the role SQL from AI apps runs as.
--
-- Like nousviz_query (033), but its grants are the AI view of plugin data:
-- the API grants it SELECT on plugin tables at startup and on every plugin
-- install or update, leaving out what a plugin's `ai:` block in plugin.yaml
-- hides (`allowed: false`, `exclude_tables`, `exclude_columns`). Hidden
-- columns get no column grant, so Postgres itself refuses any query that
-- touches them, however it is written. Core tables and data schemas are
-- never granted.
--
-- Creating a role needs a superuser: scripts/update.sh runs migrations as
-- postgres. The API connects as nousviz and switches to nousviz_ai.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nousviz_ai') THEN
        CREATE ROLE nousviz_ai NOLOGIN;
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'nousviz') THEN
        GRANT nousviz_ai TO nousviz;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO nousviz_ai;
