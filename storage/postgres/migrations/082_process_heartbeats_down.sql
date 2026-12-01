-- Down for migration 082 (B350). Manual only.
-- The scheduler, jobs worker and alert runner log a warning and carry on
-- when the table is missing.
DROP TABLE IF EXISTS process_heartbeats;
