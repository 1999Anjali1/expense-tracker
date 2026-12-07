"""add incomes table

Revision ID: 9055ff1b35a5
Revises: 267b4f81b012
Create Date: 2026-12-07 20:01:46.530798

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9055ff1b35a5'
down_revision: Union[str, Sequence[str], None] = '267b4f81b012'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the incomes table (money coming in, per user)."""
    op.create_table(
        "incomes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=100), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_incomes_user_id_users",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_incomes"),
    )
    with op.batch_alter_table("incomes") as batch_op:
        batch_op.create_index("ix_incomes_user_id", ["user_id"], unique=False)
        batch_op.create_index("ix_incomes_received_on", ["received_on"], unique=False)


def downgrade() -> None:
    """Undo: remove the incomes table."""
    with op.batch_alter_table("incomes") as batch_op:
        batch_op.drop_index("ix_incomes_received_on")
        batch_op.drop_index("ix_incomes_user_id")
    op.drop_table("incomes")
