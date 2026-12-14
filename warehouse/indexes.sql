CREATE INDEX IF NOT EXISTS zone_accepted_idx ON orders (zone, accepted_at);
CREATE INDEX IF NOT EXISTS merchant_accepted_idx ON orders (merchant_id, accepted_at);
