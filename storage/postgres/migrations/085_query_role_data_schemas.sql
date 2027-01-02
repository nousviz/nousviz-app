-- Migration 085: what nousviz_query may read (signed-in /api/query, B354)
--
-- Signed-in /api/query used to run as the app role, guarded only by a
-- regex. It now runs as nousviz_query, in a read-only transaction, for
-- every caller. nousviz_query could read plugin tables (granted at plugin
-- install) and app_logs. This migration lines it up with what queries and
-- dashboards are allowed to read:
--
-- 1. Data schemas. Every schema other than public, pg_* and
--    information_schema that the app role owns (data loaded next to
--    NousViz, e.g. a demo or ETL schema) becomes readable: USAGE on the
--    schema, SELECT on its tables, and SELECT on tables the app role
--    creates there later. Saved dashboards that read such schemas keep
--    working. Core tables all live in public, so none is exposed.
--    The API repeats this at startup for schemas created later
--    (NOUSVIZ_QUERY_DATA_SCHEMAS=off turns that off).
--    "The app role" is current_user, so this step runs only when the
--    migration runs as the app role (deploy-local.sh). scripts/update.sh
--    runs migrations as the postgres superuser, whose own schemas
--    (extension schemas such as cron) must not be exposed; there the
--    step is skipped and the API's startup grant, which always runs as
--    the app role, does it when update.sh reloads the API.
-- 2. app_logs. Granted in 040 for a logs endpoint that now reads it as the
--    app role. Nothing reads it as nousviz_query any more, and the query
--    API refuses core tables, so the grant goes. app_logs is owned by the
--    postgres superuser: if this runs as the app role the REVOKE can't
--    apply, which only leaves a warning (the query API still refuses it).
--
-- Safe to re-run.

DO $$
DECLARE
    s RECORD;
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nousviz_query') THEN
        RAISE WARNING 'nousviz_query role missing; apply 033_readonly_query_role.sql first.';
        RETURN;
    END IF;

    IF (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) THEN
        RAISE NOTICE 'Running as a superuser: data schema grants are left to the API startup step.';
    ELSE
    FOR s IN
        SELECT n.nspname
        FROM pg_namespace n
        WHERE n.nspowner = (SELECT oid FROM pg_roles WHERE rolname = current_user)
          AND n.nspname <> 'public'
          AND n.nspname <> 'information_schema'
          AND n.nspname NOT LIKE 'pg\_%'
    LOOP
        BEGIN
            EXECUTE format('GRANT USAGE ON SCHEMA %I TO nousviz_query', s.nspname);
            EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO nousviz_query', s.nspname);
            EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT ON TABLES TO nousviz_query', s.nspname);
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Could not grant read on schema % to nousviz_query: %', s.nspname, SQLERRM;
        END;
    END LOOP;
    END IF;

    IF EXISTS (SELECT FROM information_schema.tables
               WHERE table_schema = 'public' AND table_name = 'app_logs') THEN
        BEGIN
            REVOKE SELECT ON app_logs FROM nousviz_query;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Could not revoke SELECT on app_logs from nousviz_query (%). The query API refuses app_logs regardless. A superuser can run: REVOKE SELECT ON app_logs FROM nousviz_query;', SQLERRM;
        END;
    END IF;
END
$$;
