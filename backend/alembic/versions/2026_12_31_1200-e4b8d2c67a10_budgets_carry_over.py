"""budgets can carry unspent money over

Revision ID: e4b8d2c67a10
Revises: c7e2a9d41b55
Create Date: 2026-12-31 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e4b8d2c67a10'
down_revision: Union[str, Sequence[str], None] = 'c7e2a9d41b55'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("budgets", "category_budgets")


def upgrade() -> None:
    """Existing budgets stay as they are: carrying over is off until the user turns it on."""
    for table in TABLES:
        op.add_column(table, sa.Column("carry_from", sa.String(length=7), nullable=True))
        op.add_column(table, sa.Column("carry_base", sa.Numeric(18, 2, asdecimal=False),
                                       server_default="0", nullable=False))


def downgrade() -> None:
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_column("carry_base")
            batch.drop_column("carry_from")
