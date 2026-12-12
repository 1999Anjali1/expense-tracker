"""add recurring expenses table

Revision ID: 4909b0e01f79
Revises: 4a1c9e7b2d35
Create Date: 2026-12-12 16:48:21.350935

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4909b0e01f79'
down_revision: Union[str, Sequence[str], None] = '4a1c9e7b2d35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the recurring_expenses table (monthly expenses such as rent)."""
    op.create_table(
        "recurring_expenses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=100), nullable=False),
        sa.Column("day_of_month", sa.SmallInteger(), nullable=False),
        sa.Column("next_due", sa.Date(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                name="fk_recurring_expenses_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_recurring_expenses"),
    )
    with op.batch_alter_table("recurring_expenses") as batch_op:
        batch_op.create_index("ix_recurring_expenses_user_id", ["user_id"], unique=False)
        batch_op.create_index("ix_recurring_expenses_next_due", ["next_due"], unique=False)


def downgrade() -> None:
    """Undo: remove the recurring_expenses table (the expenses it created are kept)."""
    with op.batch_alter_table("recurring_expenses") as batch_op:
        batch_op.drop_index("ix_recurring_expenses_next_due")
        batch_op.drop_index("ix_recurring_expenses_user_id")
    op.drop_table("recurring_expenses")
