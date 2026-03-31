"""add user_id to products and publications

Revision ID: 004_add_user_id_products_publications
Revises: 003_add_campaign_user_id
Create Date: 2026-03-31
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "004_add_user_id_products_publications"
down_revision = "003_add_campaign_user_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("user_id", sa.String(length=64), nullable=True))
    op.create_index(op.f("ix_products_user_id"), "products", ["user_id"], unique=False)

    op.add_column("publications", sa.Column("user_id", sa.String(length=64), nullable=True))
    op.create_index(op.f("ix_publications_user_id"), "publications", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_publications_user_id"), table_name="publications")
    op.drop_column("publications", "user_id")

    op.drop_index(op.f("ix_products_user_id"), table_name="products")
    op.drop_column("products", "user_id")

