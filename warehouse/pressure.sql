-- Additive migration for an operations question. No change to quote schema or model.
CREATE OR REPLACE FUNCTION public.zone_pressure(market smallint, as_of timestamptz)
RETURNS TABLE (
    latest_orders bigint, previous_orders bigint, reports bigint,
    gridlock_reports bigint, missing_prep bigint
)
LANGUAGE SQL STABLE SECURITY INVOKER AS $$
    SELECT count(*) FILTER (WHERE accepted_at >= as_of - interval '15 minutes'),
           count(*) FILTER (WHERE accepted_at < as_of - interval '15 minutes'),
           count(traffic),
           count(*) FILTER (WHERE traffic = 'gridlock'),
           count(*) FILTER (WHERE prep_minutes IS NULL)
    FROM public.orders
    WHERE zone = market AND accepted_at >= as_of - interval '1 hour' AND accepted_at < as_of
$$;
REVOKE EXECUTE ON FUNCTION public.zone_pressure(smallint, timestamptz) FROM public;
GRANT EXECUTE ON FUNCTION public.zone_pressure(smallint, timestamptz) TO eta_reader;
