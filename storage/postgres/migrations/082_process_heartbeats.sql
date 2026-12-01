-- Migration 082: process_heartbeats (B350 / v1.2.0)
--
-- One row per background process, so core can say whether the scheduler,
-- the jobs worker and the alert runner are running. Before B350 the jobs
-- worker recorded nothing while idle, so "no worker" and "nothing to do"
-- looked the same, and a server restart that did not bring the processes
-- back went unnoticed.
--
-- Written by:
--   - run_scheduler.py  every poll (about 30 s)
--   - run_jobs.py       at most every 30 s, idle or busy
--   - run_alerts.py     once per run (hourly)
--
-- Read by:
--   - GET /api/health/background, GET /api/health/background/ok
--   - nousviz_sdk.jobs.runner_status()
--
-- The table never grows: the primary key is the process name.

CREATE TABLE IF NOT EXISTS process_heartbeats (
    process      TEXT        PRIMARY KEY,           -- 'scheduler' | 'jobs-worker' | 'alerts'
    instance     TEXT        NOT NULL,              -- host:pid of the process that wrote last
    started_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Grants. nousviz writes (the processes run as nousviz). nousviz_plugin
-- reads, so the SDK can tell a plugin whether a queued run will start.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz') THEN
        EXECUTE 'GRANT SELECT, INSERT, UPDATE, DELETE ON process_heartbeats TO nousviz';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nousviz_plugin') THEN
        EXECUTE 'GRANT SELECT ON process_heartbeats TO nousviz_plugin';
    END IF;
END $$;
