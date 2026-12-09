-- Migration 083: shared_links.notes
--
-- The share routes read and write `shared_links.notes`:
--   GET   /api/shares        selects it for every row
--   PATCH /api/shares/{id}   updates it
-- but 021_shared_links.sql never created the column, and no later migration
-- added it. On every install GET /api/shares failed with
--   UndefinedColumn: column "notes" does not exist
-- so the Shares list returned a 500.
--
-- Free-text note the owner attaches to a share link. Nullable, no default:
-- existing rows simply have no note. Safe to re-run.

ALTER TABLE shared_links ADD COLUMN IF NOT EXISTS notes TEXT;
