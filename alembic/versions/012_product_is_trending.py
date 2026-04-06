"""products.is_trending — sinal de oportunidade quente (radar AM-3).

Revision ID: 012_product_is_trending
Revises: 011_system_runtime_settings
"""

from alembic import op
import sqlalchemy as sa

revision = "012_product_is_trending"
down_revision = "011_system_runtime_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("is_trending", sa.Boolean(), nullable=True),
    )
    # Linhas já mineradas: tratar como tendência até novo scoring
    op.execute(
        """
        UPDATE products
        SET is_trending = true
        WHERE source IS NOT NULL AND mined_at IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_column("products", "is_trending")
