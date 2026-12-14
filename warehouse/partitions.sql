-- Disposable projection for the historical festival report. Never replaces orders.
CREATE TEMP TABLE monthly (LIKE flat) PARTITION BY RANGE (accepted_at);
CREATE TEMP TABLE hist_jan PARTITION OF monthly
    FOR VALUES FROM ('2025-01-01 00:00+05:30') TO ('2025-02-01 00:00+05:30');
CREATE TEMP TABLE hist_feb PARTITION OF monthly
    FOR VALUES FROM ('2025-02-01 00:00+05:30') TO ('2025-03-01 00:00+05:30');
CREATE TEMP TABLE hist_mar PARTITION OF monthly
    FOR VALUES FROM ('2025-03-01 00:00+05:30') TO ('2025-04-01 00:00+05:30');
CREATE TEMP TABLE hist_apr PARTITION OF monthly
    FOR VALUES FROM ('2025-04-01 00:00+05:30') TO ('2025-05-01 00:00+05:30');
CREATE TEMP TABLE hist_may PARTITION OF monthly
    FOR VALUES FROM ('2025-05-01 00:00+05:30') TO ('2025-06-01 00:00+05:30');
INSERT INTO monthly SELECT * FROM flat;
CREATE INDEX ON flat (zone, accepted_at);
CREATE INDEX ON flat (merchant_id, accepted_at);
CREATE INDEX ON monthly (zone, accepted_at);
CREATE INDEX ON monthly (merchant_id, accepted_at);
ANALYZE flat;
ANALYZE monthly;
