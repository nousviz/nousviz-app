-- Manual rollback for 089_ai_charts.sql. Never run by the forward runner.
-- Chart links AI apps gave people stop opening ("not found").

DROP TABLE IF EXISTS ai_charts;
