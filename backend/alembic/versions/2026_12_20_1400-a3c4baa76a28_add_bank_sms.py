"""add bank sms

Revision ID: a3c4baa76a28
Revises: a91d3f6c2e85
Create Date: 2026-12-20 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c4baa76a28'
down_revision: Union[str, Sequence[str], None] = 'a91d3f6c2e85'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Bank SMS: the phone link, the received messages, learned shop categories,
    and where an expense came from (expenses.source)."""
    op.create_table('merchant_rules',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('merchant_key', sa.String(length=100), nullable=False),
    sa.Column('category', sa.String(length=20), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_merchant_rules_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_merchant_rules')),
    sa.UniqueConstraint('user_id', 'merchant_key', name='uq_merchant_rules_user_merchant')
    )
    with op.batch_alter_table('merchant_rules', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_merchant_rules_user_id'), ['user_id'], unique=False)

    op.create_table('sms_links',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sms_links_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sms_links')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_sms_links_token_hash')),
    sa.UniqueConstraint('user_id', name=op.f('uq_sms_links_user_id'))
    )
    op.create_table('sms_messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('sender', sa.String(length=40), nullable=True),
    sa.Column('text', sa.String(length=1000), nullable=False),
    sa.Column('kind', sa.String(length=12), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=120), nullable=False),
    sa.Column('amount', sa.Numeric(precision=12, scale=2, asdecimal=False), nullable=True),
    sa.Column('currency', sa.String(length=3), nullable=True),
    sa.Column('merchant', sa.String(length=100), nullable=True),
    sa.Column('card_last4', sa.String(length=4), nullable=True),
    sa.Column('paid_at', sa.DateTime(), nullable=True),
    sa.Column('fingerprint', sa.String(length=64), nullable=False),
    sa.Column('expense_id', sa.Integer(), nullable=True),
    sa.Column('income_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['expense_id'], ['expenses.id'], name=op.f('fk_sms_messages_expense_id_expenses'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['income_id'], ['incomes.id'], name=op.f('fk_sms_messages_income_id_incomes'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sms_messages_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sms_messages')),
    sa.UniqueConstraint('user_id', 'fingerprint', name='uq_sms_messages_user_fingerprint')
    )
    with op.batch_alter_table('sms_messages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_sms_messages_received_at'), ['received_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_sms_messages_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_sms_messages_user_id'), ['user_id'], unique=False)

    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=10), nullable=True))



def downgrade() -> None:
    """Remove the bank SMS tables."""
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.drop_column('source')

    with op.batch_alter_table('sms_messages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_sms_messages_user_id'))
        batch_op.drop_index(batch_op.f('ix_sms_messages_status'))
        batch_op.drop_index(batch_op.f('ix_sms_messages_received_at'))

    op.drop_table('sms_messages')
    op.drop_table('sms_links')
    with op.batch_alter_table('merchant_rules', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_merchant_rules_user_id'))

    op.drop_table('merchant_rules')
