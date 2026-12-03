CREATE TABLE IF NOT EXISTS bookings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id text NOT NULL,
    starts_at timestamptz NOT NULL,
    UNIQUE (resource_id, starts_at)
);
