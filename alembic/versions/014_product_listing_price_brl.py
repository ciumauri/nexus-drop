"""Preço de listagem BRL na vitrine; cost_usd opcional (custo fornecedor).

Revision ID: 014_product_listing_price_brl
Revises: 013_user_mined_product_shortlist
"""

from alembic import op
import sqlalchemy as sa

revision = "014_product_listing_price_brl"
down_revision = "013_user_mined_product_shortlist"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("listing_price_brl", sa.Float(), nullable=True),
    )
    op.alter_column(
        "products",
        "cost_usd",
        existing_type=sa.Float(),
        nullable=True,
    )
    op.alter_column(
        "opportunities",
        "cost_usd",
        existing_type=sa.Float(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute(
        sa.text("UPDATE products SET cost_usd = 0 WHERE cost_usd IS NULL")
    )
    op.execute(
        sa.text("UPDATE opportunities SET cost_usd = 0 WHERE cost_usd IS NULL")
    )
    op.alter_column(
        "opportunities",
        "cost_usd",
        existing_type=sa.Float(),
        nullable=False,
    )
    op.alter_column(
        "products",
        "cost_usd",
        existing_type=sa.Float(),
        nullable=False,
    )
    op.drop_column("products", "listing_price_brl")
