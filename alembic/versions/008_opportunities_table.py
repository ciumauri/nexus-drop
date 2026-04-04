"""Tabela opportunities (AM-5) — fila de oportunidades ligada a products

Revision ID: 008_opportunities
Revises: 007_publication_listing_prices
Create Date: 2026-04-03
"""

from alembic import op
import sqlalchemy as sa


revision = "008_opportunities"
down_revision = "007_publication_listing_prices"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opportunities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("external_url", sa.Text(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("cognitive_selection", sa.JSON(), nullable=True),
        sa.Column("mined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_opportunities_user_id"), "opportunities", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_opportunities_user_id"), table_name="opportunities")
    op.drop_table("opportunities")
