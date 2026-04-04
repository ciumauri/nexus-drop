"""system_runtime_settings + profiles.is_platform_admin

Revision ID: 011_system_runtime_settings
Revises: 010_product_seller_shortlist
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision = "011_system_runtime_settings"
down_revision = "010_product_seller_shortlist"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_runtime_settings",
        sa.Column("key", sa.String(128), primary_key=True, nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    bind = op.get_bind()
    insp = inspect(bind)
    names = insp.get_table_names(schema="public")
    if "profiles" in names:
        op.execute(
            text(
                "ALTER TABLE public.profiles "
                "ADD COLUMN IF NOT EXISTS is_platform_admin BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )


def downgrade() -> None:
    op.drop_table("system_runtime_settings")
