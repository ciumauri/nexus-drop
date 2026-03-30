"""campaign cognitive_selection JSON

Revision ID: 002
Revises: 001
"""
from alembic import op
import sqlalchemy as sa


revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "campaigns",
        sa.Column("cognitive_selection", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("campaigns", "cognitive_selection")
