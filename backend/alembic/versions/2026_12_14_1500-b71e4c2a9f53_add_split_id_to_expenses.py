"""add split id to expenses

Revision ID: b71e4c2a9f53
Revises: 3f6b2d8e1a04
Create Date: 2026-12-14 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b71e4c2a9f53'
down_revision: Union[str, Sequence[str], None] = '3f6b2d8e1a04'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Expenses that are parts of one split receipt share a split_id."""
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('split_id', sa.String(length=32), nullable=True))
        batch_op.create_index(batch_op.f('ix_expenses_split_id'), ['split_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_expenses_split_id'))
        batch_op.drop_column('split_id')
