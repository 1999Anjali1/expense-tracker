"""add currency to users

Revision ID: 95abdf821831
Revises: 4909b0e01f79
Create Date: 2026-12-12 17:22:23.895794

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '95abdf821831'
down_revision: Union[str, Sequence[str], None] = '4909b0e01f79'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the currency each user wants amounts shown in. Existing users get QAR."""
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("currency", sa.String(length=3), server_default="QAR",
                                      nullable=False))


def downgrade() -> None:
    """Undo: remove the currency column."""
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("currency")
