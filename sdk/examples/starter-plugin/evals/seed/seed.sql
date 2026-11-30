-- Made-up rows for trying the golden questions on a test instance.
-- Synthetic data only: never copy rows from a real install.

INSERT INTO starter_items (name, status, created_at, updated_at) VALUES
    ('Example item A', 'active',   now() - interval '40 days', now() - interval '2 days'),
    ('Example item B', 'active',   now() - interval '21 days', now() - interval '21 days'),
    ('Example item C', 'inactive', now() - interval '200 days', now() - interval '120 days'),
    ('Example item D', 'archived', now() - interval '300 days', now() - interval '5 days'),
    ('Example item E', 'active',   now() - interval '3 days',  now() - interval '3 days')
ON CONFLICT (name) DO NOTHING;

INSERT INTO starter_events (event_type, detail, created_at) VALUES
    ('sync', '{"rows_synced": 5}', now() - interval '6 hours'),
    ('sync', '{"rows_synced": 4}', now() - interval '30 hours');

INSERT INTO starter_analytics (day, items_total, items_new) VALUES
    (current_date - 2, 4, 0),
    (current_date - 1, 4, 0),
    (current_date,     5, 1)
ON CONFLICT (day) DO NOTHING;
