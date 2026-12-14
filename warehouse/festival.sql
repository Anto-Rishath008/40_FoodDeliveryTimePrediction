SELECT zone, count(*) AS orders,
       count(traffic) AS traffic_reports,
       count(*) FILTER (WHERE traffic = 'gridlock') AS gridlock_reports,
       count(*) FILTER (WHERE prep_minutes IS NULL) AS missing_prep
FROM {table}
WHERE accepted_at >= %(start)s AND accepted_at < %(end)s
GROUP BY zone ORDER BY zone
