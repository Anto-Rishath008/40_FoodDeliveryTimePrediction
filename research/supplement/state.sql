-- Disposable, quote-only projection. Compute typed per-quote state for later requests.
-- Ties share one prefix position. All lookups below select strictly earlier positions.
CREATE TABLE state AS
SELECT zone, merchant_id, accepted_at, prep_minutes, traffic, weather, active_orders,
       prep_minutes::float8 - avg(prep_minutes::float8) OVER merchant AS prep_anomaly,
       count(*) OVER (ORDER BY accepted_at RANGE UNBOUNDED PRECEDING) AS city_position,
       count(*) OVER (PARTITION BY zone ORDER BY accepted_at RANGE UNBOUNDED PRECEDING) AS zone_position
FROM orders
WINDOW merchant AS (PARTITION BY merchant_id ORDER BY accepted_at
    RANGE BETWEEN INTERVAL '56 days' PRECEDING AND INTERVAL '1 microsecond' PRECEDING);

CREATE INDEX by_city ON state(accepted_at) INCLUDE(city_position,weather);
CREATE INDEX by_zone ON state(zone,accepted_at) INCLUDE(zone_position,active_orders,traffic,prep_anomaly,weather);
CREATE INDEX by_merchant ON orders(merchant_id,accepted_at) INCLUDE(prep_minutes);
CREATE INDEX release_zone ON orders(zone,accepted_at) INCLUDE(prep_minutes,traffic);
ANALYZE orders;
ANALYZE state;
