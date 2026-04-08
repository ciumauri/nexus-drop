"""Favoritos por utilizador em produtos da vitrine minerada (user_id NULL).

Revision ID: 013_user_mined_product_shortlist
Revises: 012_product_is_trending
"""

from alembic import op
import sqlalchemy as sa

revision = "013_user_mined_product_shortlist"
down_revision = "012_product_is_trending"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_mined_product_shortlist",
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "product_id"),
    )
    op.create_index(
        "ix_user_mined_shortlist_user_created",
        "user_mined_product_shortlist",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_mined_shortlist_user_created", table_name="user_mined_product_shortlist")
    op.drop_table("user_mined_product_shortlist")
