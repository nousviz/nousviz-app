-- Manual rollback for 086_ai_access.sql. Never run by the forward runner.
-- Disconnects every AI app, revokes API keys that belong to a person (they
-- would otherwise become owner-less keys with wider reach), and forgets who
-- had AI access and which plugins AI could use.

DROP TABLE IF EXISTS ai_oauth_codes;
DROP TABLE IF EXISTS ai_oauth_tokens;
DROP TABLE IF EXISTS ai_oauth_grants;
DROP TABLE IF EXISTS ai_oauth_clients;
UPDATE api_keys SET revoked_at = now() WHERE user_id IS NOT NULL AND revoked_at IS NULL;
DROP INDEX IF EXISTS idx_api_keys_user;
ALTER TABLE api_keys DROP COLUMN IF EXISTS user_id;
ALTER TABLE users DROP COLUMN IF EXISTS ai_connections;
ALTER TABLE users DROP COLUMN IF EXISTS ai_plugins;
ALTER TABLE users DROP COLUMN IF EXISTS ai_access;
