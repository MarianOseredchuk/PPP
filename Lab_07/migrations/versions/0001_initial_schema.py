"""initial schema: categories and financial_operations

Revision ID: 0001
Revises:
Create Date: 2026-11-20
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.CheckConstraint("kind IN ('income', 'expense')", name="ck_categories_kind"),
    )
    op.create_table(
        "financial_operations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("type", sa.String(10), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_operations_amount_positive"),
        sa.CheckConstraint("type IN ('income', 'expense')", name="ck_operations_type"),
    )
    op.create_index("ix_operations_date", "financial_operations", ["date"])


def downgrade() -> None:
    op.drop_index("ix_operations_date", table_name="financial_operations")
    op.drop_table("financial_operations")
    op.drop_table("categories")
