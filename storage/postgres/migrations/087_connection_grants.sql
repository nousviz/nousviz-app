-- Migration 087: connection_grants — who may query an external database
-- connection (MySQL, ClickHouse, ...) through /api/query and AI tools.
--
-- Admins (plugins.configure) always may. Everyone else needs a row here,
-- for themselves or for their role. No rows are seeded: on upgrade, existing
-- connections become admin-only until an admin grants them (decision B358).
--
-- connection_id has no foreign key on purpose: connections are deleted by
-- several code paths; a grant for a deleted connection matches nothing and
-- is removed with it by routes/connections.py. Safe to re-run.

CREATE TABLE IF NOT EXISTS connection_grants (
    connection_id  UUID        NOT NULL,
    principal_type TEXT        NOT NULL CHECK (principal_type IN ('user', 'role')),
    principal      TEXT        NOT NULL,
    granted_by     UUID        REFERENCES users(id) ON DELETE SET NULL,
    granted_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (connection_id, principal_type, principal)
);

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON connection_grants TO nousviz';
    END IF;
END $$;
