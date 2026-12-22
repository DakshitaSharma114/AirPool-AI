"""Initial schema: users, airports, flights, ride_requests

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.execute("""
    CREATE TABLE users (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        email text NOT NULL,
        password_hash text NOT NULL,
        full_name text NOT NULL,
        phone text NOT NULL,
        gender text NOT NULL CHECK (gender IN ('female', 'male', 'other', 'undisclosed')),
        verification_status text NOT NULL DEFAULT 'unverified'
            CHECK (verification_status IN ('unverified', 'pending', 'verified')),
        created_at timestamptz NOT NULL DEFAULT now(),
        CONSTRAINT users_email_unique UNIQUE (email),
        CONSTRAINT users_email_lowercase CHECK (email = lower(email))
    )""")

    # lat/lng are what the app reads and writes. The database derives a spatial column from
    # them, so PostGIS queries (nearby drops, distances) stay possible without extra code.
    op.execute("""
    CREATE TABLE airports (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        code text NOT NULL UNIQUE,
        name text NOT NULL,
        lat double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
        lng double precision NOT NULL CHECK (lng BETWEEN -180 AND 180),
        location geography(Point, 4326) GENERATED ALWAYS AS
            (ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography) STORED
    )""")
    op.execute("CREATE INDEX airports_location_gist ON airports USING GIST (location)")

    op.execute("""
    CREATE TABLE flights (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        flight_no text NOT NULL,
        airline text NOT NULL,
        airport_id uuid NOT NULL REFERENCES airports (id),
        terminal text NOT NULL,
        scheduled_arrival timestamptz NOT NULL,
        estimated_arrival timestamptz NOT NULL,
        status text NOT NULL DEFAULT 'scheduled'
            CHECK (status IN ('scheduled', 'delayed', 'landed'))
    )""")
    op.execute("CREATE INDEX flights_lookup ON flights (flight_no, estimated_arrival)")

    op.execute("""
    CREATE TABLE ride_requests (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id uuid NOT NULL REFERENCES users (id),
        flight_id uuid NOT NULL REFERENCES flights (id),
        airport_id uuid NOT NULL REFERENCES airports (id),
        flight_no text NOT NULL,
        terminal text NOT NULL,
        drop_label text NOT NULL,
        drop_lat double precision NOT NULL CHECK (drop_lat BETWEEN -90 AND 90),
        drop_lng double precision NOT NULL CHECK (drop_lng BETWEEN -180 AND 180),
        drop_location geography(Point, 4326) GENERATED ALWAYS AS
            (ST_SetSRID(ST_MakePoint(drop_lng, drop_lat), 4326)::geography) STORED,
        ready_at timestamptz NOT NULL,
        max_wait_minutes integer NOT NULL CHECK (max_wait_minutes BETWEEN 5 AND 60),
        bags integer NOT NULL CHECK (bags BETWEEN 0 AND 4),
        seats_needed integer NOT NULL DEFAULT 1 CHECK (seats_needed BETWEEN 1 AND 4),
        women_only boolean NOT NULL DEFAULT false,
        status text NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'matched', 'cancelled', 'expired')),
        solo_fare_paise bigint NOT NULL CHECK (solo_fare_paise >= 0),
        created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX ride_requests_drop_gist ON ride_requests USING GIST (drop_location)")
    op.execute("CREATE INDEX ride_requests_matching ON ride_requests (status, ready_at)")
    op.execute("CREATE INDEX ride_requests_user ON ride_requests (user_id, created_at DESC)")
    # One active request per rider per flight, enforced by the database itself.
    op.execute("""CREATE UNIQUE INDEX ride_requests_one_active
        ON ride_requests (user_id, flight_id) WHERE status IN ('pending', 'matched')""")


def downgrade() -> None:
    for table in ("ride_requests", "flights", "airports", "users"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
