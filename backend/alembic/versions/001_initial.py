"""initial schema

Revision ID: 001_initial
Revises:
Create Date: 2026-12-22
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(200)),
        sa.Column("role", sa.String(50)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_index("ix_users_org_id", "users", ["org_id"])
    op.create_table(
        "datasets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("is_synthetic", sa.Boolean()),
        sa.Column("record_count", sa.Integer()),
        sa.Column("duplicate_count", sa.Integer()),
        sa.Column("provenance_note", sa.Text()),
        sa.Column("license_note", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_datasets_org_id", "datasets", ["org_id"])
    op.create_table(
        "businesses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("industry", sa.String(80), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("zip_code", sa.String(10)),
        sa.Column("address", sa.String(255)),
        sa.Column("lat", sa.Float()),
        sa.Column("lng", sa.Float()),
        sa.Column("is_synthetic", sa.Boolean()),
        sa.UniqueConstraint("org_id", "dataset_id", "name", "city", name="uq_business_identity"),
    )
    op.create_index("ix_businesses_org_id", "businesses", ["org_id"])
    op.create_table(
        "reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id"), nullable=False),
        sa.Column("business_id", sa.String(36), sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("external_id", sa.String(120)),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("rating", sa.Float()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("source", sa.String(80)),
        sa.Column("source_url", sa.String(500)),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("zip_code", sa.String(10)),
        sa.Column("industry", sa.String(80), nullable=False),
        sa.Column("lat", sa.Float()),
        sa.Column("lng", sa.Float()),
        sa.Column("is_synthetic", sa.Boolean()),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("org_id", "dataset_id", "content_hash", name="uq_review_dedup"),
    )
    op.create_index("ix_reviews_org_id", "reviews", ["org_id"])
    op.create_table(
        "review_classifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("review_id", sa.String(36), sa.ForeignKey("reviews.id"), nullable=False, unique=True),
        sa.Column("sentiment", sa.String(20)),
        sa.Column("sentiment_score", sa.Float()),
        sa.Column("aspects", sa.JSON()),
        sa.Column("complaints", sa.JSON()),
        sa.Column("requests", sa.JSON()),
        sa.Column("unmet_needs", sa.JSON()),
        sa.Column("purchase_intent", sa.String(20)),
        sa.Column("willingness_to_pay", sa.Boolean()),
        sa.Column("travel_minutes", sa.Integer()),
        sa.Column("competitor_weaknesses", sa.JSON()),
        sa.Column("explicit_statements", sa.JSON()),
        sa.Column("inferred_conclusions", sa.JSON()),
        sa.Column("classifier_version", sa.String(40)),
    )
    op.create_table(
        "analyses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("dataset_id", sa.String(36), sa.ForeignKey("datasets.id")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("city", sa.String(120)),
        sa.Column("zip_code", sa.String(10)),
        sa.Column("radius_miles", sa.Float()),
        sa.Column("industry", sa.String(80)),
        sa.Column("budget", sa.Float()),
        sa.Column("min_earnings", sa.Float()),
        sa.Column("max_employees", sa.Integer()),
        sa.Column("status", sa.String(40)),
        sa.Column("saved", sa.Boolean()),
        sa.Column("record_count", sa.Integer()),
        sa.Column("results", sa.JSON()),
        sa.Column("limitations", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "saved_searches",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("analysis_id", sa.String(36), sa.ForeignKey("analyses.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36)),
        sa.Column("user_id", sa.String(36)),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("detail", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    for table in [
        "audit_logs",
        "saved_searches",
        "analyses",
        "review_classifications",
        "reviews",
        "businesses",
        "datasets",
        "users",
        "organizations",
    ]:
        op.drop_table(table)
