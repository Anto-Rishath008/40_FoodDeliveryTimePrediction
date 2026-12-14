SELECT count(*) FILTER (WHERE accepted_at >= %(at)s - interval '15 minutes') AS arrivals_15,
       count(*) AS arrivals_60,
       round(avg(prep_minutes), 4) AS recent_prep,
       round(avg((traffic IN ('heavy','gridlock'))::int), 4) AS busy_share
FROM orders
WHERE zone = %(zone)s AND accepted_at >= %(at)s - interval '1 hour' AND accepted_at < %(at)s
