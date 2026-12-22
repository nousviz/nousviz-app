-- Migration 084: user_favorite_plugins
--
-- Which installed plugins each user has starred. Favourites are a personal
-- display preference: they pin a plugin into the sidebar's Favourites
-- section and put a star beside its name. They grant no access.
--
-- plugin_id is a plain slug with no foreign key: plugins live on disk, not in
-- a table. A favourite for a plugin that was later uninstalled is ignored by
-- the UI and costs one small row. Safe to re-run.

CREATE TABLE IF NOT EXISTS user_favorite_plugins (
    user_id    UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plugin_id  TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, plugin_id)
);

-- When this runs as the postgres superuser (scripts/update.sh does), the table
-- is owned by postgres and the app's database user needs an explicit grant.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON user_favorite_plugins TO nousviz';
    END IF;
END $$;
