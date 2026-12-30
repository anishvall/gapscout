"""consumer demand acquisition tables

Revision ID: 003_consumer_demand
Revises: 002_live_geo
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_consumer_demand"
down_revision: Union[str, None] = "002_live_geo"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "consumer_feedback_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("evidence_class", sa.String(80), nullable=False),
        sa.Column("data_origin", sa.String(40), nullable=False),
        sa.Column("commercially_eligible", sa.Boolean(), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("org_id", "content_hash", name="uq_consumer_feedback_hash"),
    )
    op.create_index("ix_consumer_feedback_records_org_id", "consumer_feedback_records", ["org_id"])
    op.create_index("ix_consumer_feedback_records_content_hash", "consumer_feedback_records", ["content_hash"])
    op.create_table(
        "consumer_surveys",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("industry", sa.String(80)),
        sa.Column("city", sa.String(120)),
        sa.Column("postal_code", sa.String(10)),
        sa.Column("lat", sa.Float()),
        sa.Column("lng", sa.Float()),
        sa.Column("questions", sa.JSON()),
        sa.Column("disclosure", sa.Text()),
        sa.Column("distribution_mode", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_consumer_surveys_org_id", "consumer_surveys", ["org_id"])
    op.create_table(
        "consumer_survey_responses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("survey_id", sa.String(36), sa.ForeignKey("consumer_surveys.id"), nullable=False),
        sa.Column("org_id", sa.String(36), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_consumer_survey_responses_survey_id", "consumer_survey_responses", ["survey_id"])
    op.create_index("ix_consumer_survey_responses_org_id", "consumer_survey_responses", ["org_id"])


def downgrade() -> None:
    op.drop_table("consumer_survey_responses")
    op.drop_table("consumer_surveys")
    op.drop_table("consumer_feedback_records")
