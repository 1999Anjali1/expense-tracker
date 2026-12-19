"""add currency conversion

Revision ID: 7c2f5e9a1b44
Revises: e4a7b9c1d362
Create Date: 2026-12-19 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7c2f5e9a1b44'
down_revision: Union[str, Sequence[str], None] = 'e4a7b9c1d362'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Expenses paid in another currency, and saved daily exchange rates."""
    op.create_table('exchange_rates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('base', sa.String(length=3), nullable=False),
    sa.Column('quote', sa.String(length=3), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('rate', sa.Numeric(precision=18, scale=8, asdecimal=False), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_exchange_rates')),
    sa.UniqueConstraint('base', 'quote', 'day', name='uq_exchange_rates_pair_day')
    )
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('original_amount', sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=True))
        batch_op.add_column(sa.Column('original_currency', sa.String(length=3), nullable=True))
        batch_op.add_column(sa.Column('exchange_rate', sa.Numeric(precision=18, scale=8, asdecimal=False), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.drop_column('exchange_rate')
        batch_op.drop_column('original_currency')
        batch_op.drop_column('original_amount')

    op.drop_table('exchange_rates')
