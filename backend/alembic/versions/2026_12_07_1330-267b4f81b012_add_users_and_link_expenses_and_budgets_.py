"""add users and link expenses and budgets to users

Revision ID: 267b4f81b012
Revises: 722ae894947e
Create Date: 2026-12-07 13:30:03.192214

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '267b4f81b012'
down_revision: Union[str, Sequence[str], None] = '722ae894947e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add a users table; every expense and budget now belongs to a user."""
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.create_index("ix_users_email", ["email"], unique=True)

    # Existing rows have no owner. Until now there was only demo data, so it is removed.
    # (With real customer data we would instead create an owner and fill in user_id.)
    op.execute("DELETE FROM expenses")
    op.execute("DELETE FROM budgets")

    with op.batch_alter_table("expenses") as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=False))
        batch_op.create_index("ix_expenses_user_id", ["user_id"], unique=False)
        batch_op.create_foreign_key("fk_expenses_user_id_users", "users", ["user_id"], ["id"],
                                    ondelete="CASCADE")

    with op.batch_alter_table("budgets") as batch_op:
        batch_op.add_column(sa.Column("user_id", sa.Integer(), nullable=False))
        batch_op.create_unique_constraint("uq_budgets_user_id", ["user_id"])
        batch_op.create_foreign_key("fk_budgets_user_id_users", "users", ["user_id"], ["id"],
                                    ondelete="CASCADE")


def downgrade() -> None:
    """Undo: remove user_id from expenses and budgets, then drop the users table."""
    with op.batch_alter_table("budgets") as batch_op:
        batch_op.drop_constraint("fk_budgets_user_id_users", type_="foreignkey")
        batch_op.drop_constraint("uq_budgets_user_id", type_="unique")
        batch_op.drop_column("user_id")

    with op.batch_alter_table("expenses") as batch_op:
        batch_op.drop_constraint("fk_expenses_user_id_users", type_="foreignkey")
        batch_op.drop_index("ix_expenses_user_id")
        batch_op.drop_column("user_id")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_email")
    op.drop_table("users")
