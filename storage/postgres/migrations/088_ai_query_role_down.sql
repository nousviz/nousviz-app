-- B359 down: drop the AI query role and every grant it holds.
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'nousviz_ai') THEN
        DROP OWNED BY nousviz_ai;
        DROP ROLE nousviz_ai;
    END IF;
END
$$;
