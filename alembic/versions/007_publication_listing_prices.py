"""publications.listing_prices JSON — snapshot de preços no publish (SH-3)

Revision ID: 007_publication_listing_prices
Revises: 006_product_cognitive
Create Date: 2026-04-03
"""

from alembic import op
import sqlalchemy as sa


revision = "007_publication_listing_prices"
down_revision = "006_product_cognitive"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "publications",
        sa.Column("listing_prices", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("publications", "listing_prices")
