-- This schema is disposable and separate from development and scoring.
CREATE SCHEMA serving;
CREATE TABLE serving.feed (
    order_id bigint PRIMARY KEY CHECK (order_id > 0),
    accepted_at timestamptz NOT NULL CHECK (isfinite(accepted_at)),
    zone smallint NOT NULL CHECK (zone BETWEEN 0 AND 11),
    merchant_id integer NOT NULL CHECK (merchant_id >= 0),
    prep_minutes numeric(6,2) CHECK (prep_minutes > 0 AND prep_minutes <= 240),
    traffic text CHECK (traffic IN ('light','steady','heavy','gridlock'))
);
CREATE TABLE serving.clock (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    complete_before timestamptz NOT NULL CHECK (isfinite(complete_before)),
    last_batch text
);
-- Only the development projection is immutable. New arrivals are visible on commit.
CREATE MATERIALIZED VIEW serving.base AS
    SELECT accepted_at, zone, merchant_id, prep_minutes, traffic FROM public.orders;
CREATE VIEW serving.orders AS
    SELECT accepted_at, zone, merchant_id, prep_minutes, traffic FROM serving.base
    UNION ALL
    SELECT accepted_at, zone, merchant_id, prep_minutes, traffic FROM serving.feed;
GRANT USAGE ON SCHEMA serving TO eta_reader;
GRANT SELECT ON serving.orders TO eta_reader;
GRANT SELECT ON serving.clock TO eta_reader;
