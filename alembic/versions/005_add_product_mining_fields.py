"""add source external_url mined_at to products

Revision ID: 005_product_mining
Revises: 004_user_ids
Create Date: 2026-03-31
"""

from alembic import op
import sqlalchemy as sa


revision = "005_product_mining"
down_revision = "004_user_ids"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("source", sa.String(length=64), nullable=True))
    op.add_column("products", sa.Column("external_url", sa.Text(), nullable=True))
    op.add_column(
        "products",
        sa.Column("mined_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("products", "mined_at")
    op.drop_column("products", "external_url")
    op.drop_column("products", "source")
