"""add accounts and transfers

Revision ID: 405304b672cd
Revises: 9505e81e2516
Create Date: 2026-12-13 15:32:45.983985

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '405304b672cd'
down_revision: Union[str, Sequence[str], None] = '9505e81e2516'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Accounts (wallets), transfers, and an optional account on expenses, income and
    recurring expenses. Existing rows simply have no account."""
    op.create_table('accounts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('opening_balance', sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_accounts_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_accounts'))
    )
    with op.batch_alter_table('accounts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_accounts_user_id'), ['user_id'], unique=False)

    op.create_table('transfers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('from_account_id', sa.Integer(), nullable=False),
    sa.Column('to_account_id', sa.Integer(), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=False),
    sa.Column('made_on', sa.Date(), nullable=False),
    sa.Column('note', sa.String(length=100), nullable=False),
    sa.ForeignKeyConstraint(['from_account_id'], ['accounts.id'], name=op.f('fk_transfers_from_account_id_accounts'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['to_account_id'], ['accounts.id'], name=op.f('fk_transfers_to_account_id_accounts'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_transfers_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_transfers'))
    )
    with op.batch_alter_table('transfers', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_transfers_from_account_id'), ['from_account_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_transfers_made_on'), ['made_on'], unique=False)
        batch_op.create_index(batch_op.f('ix_transfers_to_account_id'), ['to_account_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_transfers_user_id'), ['user_id'], unique=False)

    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('account_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_expenses_account_id'), ['account_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_expenses_account_id_accounts'), 'accounts', ['account_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('incomes', schema=None) as batch_op:
        batch_op.add_column(sa.Column('account_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_incomes_account_id'), ['account_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_incomes_account_id_accounts'), 'accounts', ['account_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('recurring_expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('account_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_recurring_expenses_account_id'), ['account_id'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_recurring_expenses_account_id_accounts'), 'accounts', ['account_id'], ['id'], ondelete='SET NULL')



def downgrade() -> None:
    """Undo: remove the account links first, then transfers, then accounts."""
    with op.batch_alter_table('recurring_expenses', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_recurring_expenses_account_id_accounts'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_recurring_expenses_account_id'))
        batch_op.drop_column('account_id')

    with op.batch_alter_table('incomes', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_incomes_account_id_accounts'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_incomes_account_id'))
        batch_op.drop_column('account_id')

    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_expenses_account_id_accounts'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_expenses_account_id'))
        batch_op.drop_column('account_id')

    with op.batch_alter_table('transfers', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_transfers_user_id'))
        batch_op.drop_index(batch_op.f('ix_transfers_to_account_id'))
        batch_op.drop_index(batch_op.f('ix_transfers_made_on'))
        batch_op.drop_index(batch_op.f('ix_transfers_from_account_id'))

    op.drop_table('transfers')
    with op.batch_alter_table('accounts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_accounts_user_id'))

    op.drop_table('accounts')
