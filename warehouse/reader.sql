-- Password was passed as a bound local setting. Keep secrets out of SQL text.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'eta_reader') THEN
        CREATE ROLE eta_reader LOGIN;
    END IF;
    EXECUTE format('ALTER ROLE eta_reader PASSWORD %L', current_setting('eta.reader_password'));
END
$$;
REVOKE ALL ON orders FROM eta_reader;
GRANT SELECT (zone, merchant_id, accepted_at, prep_minutes, traffic) ON orders TO eta_reader;
ALTER ROLE eta_reader SET statement_timeout = '2s';
ALTER ROLE eta_reader SET default_transaction_read_only = on;
