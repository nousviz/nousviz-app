-- Manual rollback for 084_user_favorite_plugins.sql. Never run by the forward runner.
-- Drops every user's starred plugins.

DROP TABLE IF EXISTS user_favorite_plugins;
