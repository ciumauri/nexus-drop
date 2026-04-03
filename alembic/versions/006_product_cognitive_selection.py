"""add cognitive_selection JSON to products (AM-4)

Revision ID: 006_product_cognitive
Revises: 005_product_mining
Create Date: 2026-04-03
"""

from alembic import op
import sqlalchemy as sa


revision = "006_product_cognitive"
down_revision = "005_product_mining"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("cognitive_selection", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("products", "cognitive_selection")
