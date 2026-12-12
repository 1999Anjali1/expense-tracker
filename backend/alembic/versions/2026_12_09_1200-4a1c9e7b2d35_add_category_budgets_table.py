"""add category budgets table

Revision ID: 4a1c9e7b2d35
Revises: 9055ff1b35a5
Create Date: 2026-12-09 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a1c9e7b2d35'
down_revision: Union[str, Sequence[str], None] = '9055ff1b35a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the category_budgets table (one monthly limit per user and category)."""
    op.create_table(
        "category_budgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("monthly_amount", sa.Numeric(precision=10, scale=2, asdecimal=False),
                  nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                name="fk_category_budgets_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_category_budgets"),
        sa.UniqueConstraint("user_id", "category", name="uq_category_budgets_user_category"),
    )
    with op.batch_alter_table("category_budgets") as batch_op:
        batch_op.create_index("ix_category_budgets_user_id", ["user_id"], unique=False)


def downgrade() -> None:
    """Undo: remove the category_budgets table."""
    with op.batch_alter_table("category_budgets") as batch_op:
        batch_op.drop_index("ix_category_budgets_user_id")
    op.drop_table("category_budgets")
