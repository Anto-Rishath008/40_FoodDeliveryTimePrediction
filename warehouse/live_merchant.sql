SELECT round(avg(prep_minutes), 4) AS usual_prep, count(*) AS merchant_volume
FROM orders
WHERE merchant_id = %(merchant_id)s
  AND accepted_at >= %(at)s - interval '7 days' AND accepted_at < %(at)s
