-- Migration 090: optional expiry for API keys.
--
-- expires_at is chosen when a key is made (30, 90 or 365 days, or never).
-- A server-wide cap, NOUSVIZ_API_KEY_MAX_DAYS, is enforced on top of it
-- from each key's created_at, so it also covers keys made before this
-- column. AI connections have a cap of their own
-- (NOUSVIZ_AI_CONNECTION_MAX_DAYS), counted from when they were approved;
-- it needs no column. Safe to re-run.

ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;
