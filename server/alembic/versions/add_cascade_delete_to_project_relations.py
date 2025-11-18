"""add cascade delete to project relations

Revision ID: abc123cascade01
Revises: 5fe7e0e64c20
Create Date: 2025-11-17 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'abc123cascade01'
down_revision: Union[str, None] = '5fe7e0e64c20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop existing foreign key constraints and recreate with CASCADE

    # Chapters
    op.drop_constraint('chapters_project_id_fkey', 'chapters', type_='foreignkey')
    op.create_foreign_key(
        'chapters_project_id_fkey',
        'chapters',
        'projects',
        ['project_id'],
        ['id'],
        ondelete='CASCADE'
    )

    # Characters
    op.drop_constraint('characters_project_id_fkey', 'characters', type_='foreignkey')
    op.create_foreign_key(
        'characters_project_id_fkey',
        'characters',
        'projects',
        ['project_id'],
        ['id'],
        ondelete='CASCADE'
    )

    # Quests
    op.drop_constraint('quests_project_id_fkey', 'quests', type_='foreignkey')
    op.create_foreign_key(
        'quests_project_id_fkey',
        'quests',
        'projects',
        ['project_id'],
        ['id'],
        ondelete='CASCADE'
    )

    # World States
    op.drop_constraint('world_states_project_id_fkey', 'world_states', type_='foreignkey')
    op.create_foreign_key(
        'world_states_project_id_fkey',
        'world_states',
        'projects',
        ['project_id'],
        ['id'],
        ondelete='CASCADE'
    )


def downgrade() -> None:
    # Revert to no CASCADE on delete

    # World States
    op.drop_constraint('world_states_project_id_fkey', 'world_states', type_='foreignkey')
    op.create_foreign_key(
        'world_states_project_id_fkey',
        'world_states',
        'projects',
        ['project_id'],
        ['id']
    )

    # Quests
    op.drop_constraint('quests_project_id_fkey', 'quests', type_='foreignkey')
    op.create_foreign_key(
        'quests_project_id_fkey',
        'quests',
        'projects',
        ['project_id'],
        ['id']
    )

    # Characters
    op.drop_constraint('characters_project_id_fkey', 'characters', type_='foreignkey')
    op.create_foreign_key(
        'characters_project_id_fkey',
        'characters',
        'projects',
        ['project_id'],
        ['id']
    )

    # Chapters
    op.drop_constraint('chapters_project_id_fkey', 'chapters', type_='foreignkey')
    op.create_foreign_key(
        'chapters_project_id_fkey',
        'chapters',
        'projects',
        ['project_id'],
        ['id']
    )
