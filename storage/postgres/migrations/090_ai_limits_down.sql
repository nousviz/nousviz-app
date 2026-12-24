-- Down migration for 090_ai_limits.sql.
DROP TABLE IF EXISTS ai_running_queries;
DROP TABLE IF EXISTS ai_rate_counts;
