"""add tags

Revision ID: 3f6b2d8e1a04
Revises: 8c3e1f5a9d27
Create Date: 2026-12-14 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f6b2d8e1a04'
down_revision: Union[str, Sequence[str], None] = '8c3e1f5a9d27'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Tags (free labels per user) and which expenses have them."""
    op.create_table('tags',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=20), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_tags_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tags')),
    sa.UniqueConstraint('user_id', 'name', name='uq_tags_user_name')
    )
    with op.batch_alter_table('tags', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_tags_user_id'), ['user_id'], unique=False)

    op.create_table('expense_tags',
    sa.Column('expense_id', sa.Integer(), nullable=False),
    sa.Column('tag_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['expense_id'], ['expenses.id'], name=op.f('fk_expense_tags_expense_id_expenses'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tag_id'], ['tags.id'], name=op.f('fk_expense_tags_tag_id_tags'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('expense_id', 'tag_id', name=op.f('pk_expense_tags'))
    )
    with op.batch_alter_table('expense_tags', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_expense_tags_tag_id'), ['tag_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('expense_tags', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_expense_tags_tag_id'))

    op.drop_table('expense_tags')
    with op.batch_alter_table('tags', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_tags_user_id'))

    op.drop_table('tags')
