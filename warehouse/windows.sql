-- snapshots is a quote-only projection. Keep history until after all windows.
SELECT s.*,
       count(*) OVER short_zone AS arrivals_15,
       count(*) OVER zone_hour AS arrivals_60,
       round(avg(prep_minutes) OVER zone_hour, 4) AS recent_prep,
       round(avg((traffic IN ('heavy','gridlock'))::int) OVER zone_hour, 4) AS busy_share,
       round(avg(prep_minutes) OVER merchant_week, 4) AS usual_prep,
       count(*) OVER merchant_week AS merchant_volume
FROM snapshots AS s
WINDOW short_zone AS (
    PARTITION BY zone ORDER BY accepted_at
    RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND INTERVAL '1 microsecond' PRECEDING
), zone_hour AS (
    PARTITION BY zone ORDER BY accepted_at
    RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND INTERVAL '1 microsecond' PRECEDING
), merchant_week AS (
    PARTITION BY merchant_id ORDER BY accepted_at
    RANGE BETWEEN INTERVAL '7 days' PRECEDING AND INTERVAL '1 microsecond' PRECEDING
)
