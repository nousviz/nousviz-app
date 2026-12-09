-- Manual rollback for 083_shared_links_notes.sql. Never run by the forward runner.
-- Drops any notes owners have written on share links.

ALTER TABLE shared_links DROP COLUMN IF EXISTS notes;
