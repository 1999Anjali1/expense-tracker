"""bigger money columns

Revision ID: c7e2a9d41b55
Revises: a3c4baa76a28
Create Date: 2026-12-26 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7e2a9d41b55'
down_revision: Union[str, Sequence[str], None] = 'a3c4baa76a28'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, column, digits before, nullable): every money column
COLUMNS = [
    ("expenses", "amount", 10, False), ("expenses", "original_amount", 12, True),
    ("budgets", "monthly_amount", 10, False), ("incomes", "amount", 12, False),
    ("category_budgets", "monthly_amount", 10, False), ("loans", "balance", 12, False),
    ("loans", "monthly_payment", 12, False), ("recurring_expenses", "amount", 10, False),
    ("savings_goals", "target_amount", 12, False), ("goal_contributions", "amount", 12, False),
    ("accounts", "opening_balance", 12, False), ("transfers", "amount", 12, False),
    ("shared_expenses", "amount", 10, False), ("shared_expense_shares", "amount", 10, False),
    ("settlements", "amount", 10, False), ("sms_messages", "amount", 12, True),
]


def upgrade() -> None:
    """Room for currencies with big numbers (Indonesian rupiah, Vietnamese dong, Iranian rial):
    every money column goes from 10-12 digits to 18."""
    for table, column, old, nullable in COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(column, type_=sa.Numeric(18, 2, asdecimal=False),
                               existing_type=sa.Numeric(old, 2, asdecimal=False),
                               existing_nullable=nullable)


def downgrade() -> None:
    for table, column, old, nullable in COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(column, type_=sa.Numeric(old, 2, asdecimal=False),
                               existing_type=sa.Numeric(18, 2, asdecimal=False),
                               existing_nullable=nullable)
