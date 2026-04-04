"""products.seller_shortlist_at — favoritos (Meus produtos).

Revision ID: 010_seller_shortlist
Revises: 009_campaign_generated_images
"""

from alembic import op
import sqlalchemy as sa

revision = "010_product_seller_shortlist"
down_revision = "009_campaign_generated_images"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("seller_shortlist_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_products_user_seller_shortlist",
        "products",
        ["user_id", "seller_shortlist_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_products_user_seller_shortlist", table_name="products")
    op.drop_column("products", "seller_shortlist_at")
