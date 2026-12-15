-- Bind input instant, zone, merchant. No lookup reads the current quote or any label.
-- All calendar intervals assume the session is UTC. The research rows have whole seconds.
SELECT
  (SELECT avg(prep_minutes::float8) FROM orders
   WHERE merchant_id=req.merchant_id AND accepted_at>=req.at_time-interval '56 days'
         AND accepted_at<req.at_time) AS usual_long,
  z.*, c.*,
  coalesce((SELECT zone_position FROM state WHERE zone=req.zone AND accepted_at<req.at_time
            ORDER BY accepted_at DESC LIMIT 1),0)
  -coalesce((SELECT zone_position FROM state WHERE zone=req.zone AND accepted_at<req.at_time-interval '14 days'
            ORDER BY accepted_at DESC LIMIT 1),0) AS zn,
  coalesce((SELECT city_position FROM state WHERE accepted_at<req.at_time
            ORDER BY accepted_at DESC LIMIT 1),0)
  -coalesce((SELECT city_position FROM state WHERE accepted_at<req.at_time-interval '14 days'
            ORDER BY accepted_at DESC LIMIT 1),0) AS cn
FROM (SELECT date_bin('15 minutes',req.at_time,timestamptz '2000-01-01 00:00Z') AS edge) AS clock
CROSS JOIN LATERAL (
  SELECT count(*) FILTER (WHERE stamp>=edge) AS zq_n,
         avg(a) FILTER (WHERE stamp>=edge) AS zq_active,
         avg(t) FILTER (WHERE stamp>=edge) AS zq_traffic,
         avg(w) FILTER (WHERE stamp>=edge) AS zq_weather,
         avg(d) FILTER (WHERE stamp>=edge) AS zq_prep,
         avg(u) FILTER (WHERE stamp>=edge) AS zq_unassigned,
         avg(t) FILTER (WHERE stamp>=edge-interval '15 minutes') AS zlastq_traffic,
         count(*) FILTER (WHERE stamp>=req.at_time-interval '30 minutes') AS z30_n,
         avg(a) FILTER (WHERE stamp>=req.at_time-interval '30 minutes') AS z30_active,
         avg(t) FILTER (WHERE stamp>=req.at_time-interval '30 minutes') AS z30_traffic,
         avg(d) FILTER (WHERE stamp>=req.at_time-interval '30 minutes') AS z30_prep,
         avg(u) FILTER (WHERE stamp>=req.at_time-interval '30 minutes') AS z30_unassigned,
         count(*) FILTER (WHERE slot=1) AS n15_1, count(*) FILTER (WHERE slot=2) AS n15_2,
         count(*) FILTER (WHERE slot=3) AS n15_3, count(*) FILTER (WHERE slot=4) AS n15_4,
         count(*) FILTER (WHERE slot=5) AS n15_5, count(*) FILTER (WHERE slot=6) AS n15_6,
         count(*) FILTER (WHERE slot=7) AS n15_7, count(*) FILTER (WHERE slot=8) AS n15_8
  FROM (SELECT accepted_at AS stamp, active_orders::float8 AS a,
               (active_orders IS NULL)::int::float8 AS u, prep_anomaly AS d,
               (CASE traffic WHEN 'light' THEN 0 WHEN 'steady' THEN 1 WHEN 'heavy' THEN 2 WHEN 'gridlock' THEN 3 END)::float8 AS t,
               (CASE weather WHEN 'dry' THEN 0 WHEN 'rain' THEN 1 WHEN 'storm' THEN 2 END)::float8 AS w,
               ceil(extract(epoch FROM edge-accepted_at)/900) AS slot
        FROM state WHERE zone=req.zone AND accepted_at>=edge-interval '2 hours' AND accepted_at<req.at_time) s
) z
CROSS JOIN LATERAL (
  SELECT count(*) AS c30_n,
         avg((CASE weather WHEN 'dry' THEN 0 WHEN 'rain' THEN 1 WHEN 'storm' THEN 2 END)::float8)
             FILTER (WHERE accepted_at>=edge) AS cq_weather
  FROM state WHERE accepted_at>=req.at_time-interval '30 minutes' AND accepted_at<req.at_time
) c
