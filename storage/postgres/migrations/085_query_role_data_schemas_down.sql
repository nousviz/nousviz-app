-- Manual rollback for 085_query_role_data_schemas.sql (never run by the runner).
-- Removes nousviz_query's read access to data schemas owned by the app role
-- and restores the app_logs grant from 040. Run it as the app role (the
-- schema loop uses current_user); the app_logs GRANT needs the table owner.

DO $$
DECLARE
    s RECORD;
BEGIN
    FOR s IN
        SELECT n.nspname
        FROM pg_namespace n
        WHERE n.nspowner = (SELECT oid FROM pg_roles WHERE rolname = current_user)
          AND n.nspname <> 'public'
          AND n.nspname <> 'information_schema'
          AND n.nspname NOT LIKE 'pg\_%'
    LOOP
        EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I REVOKE SELECT ON TABLES FROM nousviz_query', s.nspname);
        EXECUTE format('REVOKE SELECT ON ALL TABLES IN SCHEMA %I FROM nousviz_query', s.nspname);
        EXECUTE format('REVOKE USAGE ON SCHEMA %I FROM nousviz_query', s.nspname);
    END LOOP;
END
$$;

GRANT SELECT ON app_logs TO nousviz_query;
