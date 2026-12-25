-- Manual rollback for 087_connection_grants.sql. Never run by the forward runner.
-- Forgets every connection grant; non-admins then lose /api/query on MySQL and
-- ClickHouse until the code that reads this table is rolled back too.

DROP TABLE IF EXISTS connection_grants;
