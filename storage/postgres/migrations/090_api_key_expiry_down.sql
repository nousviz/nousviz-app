-- Down migration for 090_api_key_expiry.sql.
ALTER TABLE api_keys DROP COLUMN IF EXISTS expires_at;
