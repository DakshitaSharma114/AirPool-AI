"""Store the road distance (and where it came from) on each ride request

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 'road' = a real route from the routing provider; 'estimate' = straight line x road factor.
    op.execute("""
    ALTER TABLE ride_requests
        ADD COLUMN drop_distance_km double precision NOT NULL DEFAULT 0
            CHECK (drop_distance_km >= 0),
        ADD COLUMN distance_source text NOT NULL DEFAULT 'estimate'
            CHECK (distance_source IN ('road', 'estimate'))
    """)
    # Rows that existed before this migration keep the defaults; new rows must say.
    op.execute("""
    ALTER TABLE ride_requests
        ALTER COLUMN drop_distance_km DROP DEFAULT,
        ALTER COLUMN distance_source DROP DEFAULT
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE ride_requests
        DROP COLUMN drop_distance_km,
        DROP COLUMN distance_source
    """)
