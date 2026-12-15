"""add dismissed suggestions

Revision ID: e4a7b9c1d362
Revises: 5d9a3c7e2b18
Create Date: 2026-12-15 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e4a7b9c1d362'
down_revision: Union[str, Sequence[str], None] = '5d9a3c7e2b18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Repeating payments the user said are not subscriptions."""
    op.create_table('dismissed_suggestions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=16), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_dismissed_suggestions_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_dismissed_suggestions')),
    sa.UniqueConstraint('user_id', 'key', name='uq_dismissed_suggestions_user_key')
    )
    with op.batch_alter_table('dismissed_suggestions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_dismissed_suggestions_user_id'), ['user_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('dismissed_suggestions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_dismissed_suggestions_user_id'))

    op.drop_table('dismissed_suggestions')
