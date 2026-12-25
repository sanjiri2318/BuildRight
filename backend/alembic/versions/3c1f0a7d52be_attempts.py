"""tries to log in and sign up

Revision ID: 3c1f0a7d52be
Revises: 8fc2be9bae49
Create Date: 2026-12-25 22:00:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = '3c1f0a7d52be'
down_revision: str | Sequence[str] | None = '8fc2be9bae49'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('attempts',
                    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
                    sa.Column('key', sa.String(length=80), nullable=False),
                    sa.Column('at', sa.DateTime(), nullable=False),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index(op.f('ix_attempts_key'), 'attempts', ['key'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_attempts_key'), table_name='attempts')
    op.drop_table('attempts')
