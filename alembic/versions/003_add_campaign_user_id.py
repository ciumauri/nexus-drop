"""add campaigns.user_id

Revision ID: 003_add_campaign_user_id
Revises: 002
Create Date: 2026-03-31
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "003_add_campaign_user_id"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("campaigns", sa.Column("user_id", sa.String(length=64), nullable=True))
    op.create_index(op.f("ix_campaigns_user_id"), "campaigns", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_campaigns_user_id"), table_name="campaigns")
    op.drop_column("campaigns", "user_id")

