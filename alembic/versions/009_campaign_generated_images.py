"""campaign.generated_images — IMG-1 (URLs temporárias DALL·E até storage IMG-2).

Revision ID: 009
Revises: 008
Create Date: 2026-04-03
"""

from alembic import op
import sqlalchemy as sa


revision = "009_campaign_generated_images"
down_revision = "008_opportunities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "campaigns",
        sa.Column("generated_images", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("campaigns", "generated_images")
