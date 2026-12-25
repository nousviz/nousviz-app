-- Down migration for 089_ai_limits.sql.
DROP TABLE IF EXISTS ai_running_queries;
DROP TABLE IF EXISTS ai_rate_counts;
