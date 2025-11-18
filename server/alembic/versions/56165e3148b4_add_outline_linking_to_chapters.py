"""add_outline_linking_to_chapters

Revision ID: 56165e3148b4
Revises: d3e71gb7g72f
Create Date: 2025-11-17 16:02:37.943044

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '56165e3148b4'
down_revision: Union[str, None] = 'd3e71gb7g72f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add outline_id foreign key column
    op.add_column('chapters', sa.Column('outline_id', sa.String(36), nullable=True))
    op.create_index('ix_chapters_outline_id', 'chapters', ['outline_id'])
    op.create_foreign_key(
        'fk_chapters_outline_id',
        'chapters',
        'outlines',
        ['outline_id'],
        ['id'],
        ondelete='SET NULL'
    )

    # Add outline linking fields
    op.add_column('chapters', sa.Column('act_number', sa.Integer(), nullable=True))
    op.add_column('chapters', sa.Column('outline_chapter_number', sa.Integer(), nullable=True))


def downgrade() -> None:
    # Remove outline linking fields
    op.drop_column('chapters', 'outline_chapter_number')
    op.drop_column('chapters', 'act_number')

    # Remove outline_id foreign key and column
    op.drop_constraint('fk_chapters_outline_id', 'chapters', type_='foreignkey')
    op.drop_index('ix_chapters_outline_id', 'chapters')
    op.drop_column('chapters', 'outline_id')
