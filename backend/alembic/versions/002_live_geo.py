"""live geographic intelligence tables

Revision ID: 002_live_geo
Revises: 001_initial
Create Date: 2026-12-22
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002_live_geo"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "geo_snapshots",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_id", sa.String(80), nullable=False),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("retrieved_at", sa.String(40), nullable=False),
        sa.Column("record_counts", sa.JSON()),
        sa.Column("sources", sa.JSON()),
        sa.Column("attribution_footer", sa.JSON()),
        sa.Column("limitations", sa.JSON()),
        sa.Column("fetch_commands", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("snapshot_id"),
    )
    op.create_table(
        "geo_markets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("geo_snapshots.id"), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.UniqueConstraint("snapshot_id", "city", name="uq_geo_market_city"),
    )
    op.create_index("ix_geo_markets_snapshot_id", "geo_markets", ["snapshot_id"])
    op.create_index("ix_geo_markets_city", "geo_markets", ["city"])
    op.create_table(
        "geo_industry_stats",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("geo_snapshots.id"), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("industry", sa.String(80), nullable=False),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.UniqueConstraint("snapshot_id", "city", "industry", name="uq_geo_industry_city"),
    )
    op.create_index("ix_geo_industry_stats_snapshot_id", "geo_industry_stats", ["snapshot_id"])
    op.create_table(
        "geo_boundaries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("geo_snapshots.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("geojson", sa.JSON()),
    )
    op.create_index("ix_geo_boundaries_snapshot_id", "geo_boundaries", ["snapshot_id"])
    op.create_table(
        "geo_competitors",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("snapshot_id", sa.String(36), sa.ForeignKey("geo_snapshots.id"), nullable=False),
        sa.Column("overture_id", sa.String(80), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("industry", sa.String(80), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("zip_code", sa.String(10)),
        sa.Column("address", sa.String(255)),
        sa.Column("lat", sa.Float()),
        sa.Column("lng", sa.Float()),
        sa.Column("basic_category", sa.String(120)),
        sa.Column("taxonomy_primary", sa.String(120)),
        sa.Column("confidence", sa.Float()),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("is_synthetic", sa.Boolean()),
        sa.UniqueConstraint("snapshot_id", "overture_id", name="uq_geo_competitor_overture"),
    )
    op.create_index("ix_geo_competitors_snapshot_id", "geo_competitors", ["snapshot_id"])
    op.create_index("ix_geo_competitors_city", "geo_competitors", ["city"])
    op.create_index("ix_geo_competitors_industry", "geo_competitors", ["industry"])


def downgrade() -> None:
    for table in [
        "geo_competitors",
        "geo_boundaries",
        "geo_industry_stats",
        "geo_markets",
        "geo_snapshots",
    ]:
        op.drop_table(table)
