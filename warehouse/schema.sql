-- One immutable quote snapshot per completed order. No realized field is
-- needed for a window. The generated completion instant gates delayed labels.
CREATE TABLE orders (
    order_id bigint PRIMARY KEY CHECK (order_id > 0),
    accepted_at timestamptz NOT NULL CHECK (isfinite(accepted_at)),
    zone smallint NOT NULL CHECK (zone BETWEEN 0 AND 11),
    merchant_id integer NOT NULL CHECK (merchant_id >= 0),
    distance_km numeric(6,2) NOT NULL CHECK (distance_km > 0 AND distance_km <= 100),
    prep_minutes numeric(6,2) CHECK (prep_minutes > 0 AND prep_minutes <= 240),
    weather text CHECK (weather IN ('dry','rain','storm')),
    traffic text CHECK (traffic IN ('light','steady','heavy','gridlock')),
    rating numeric(3,2) CHECK (rating BETWEEN 1 AND 5),
    active_orders smallint CHECK (active_orders BETWEEN 0 AND 10),
    vehicle text CHECK (vehicle IN ('cycle','motorbike','car')),
    delivery_minutes numeric(7,2) NOT NULL CHECK (delivery_minutes > 0 AND delivery_minutes < 10000),
    CHECK ((vehicle IS NULL) = (active_orders IS NULL)),
    CHECK (vehicle IS NOT NULL OR rating IS NULL)
);
