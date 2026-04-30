"""session_modes_overhaul

Revision ID: 7cb861da5064
Revises: a1b2c3d4e5f6
Create Date: 2026-04-30 03:27:42.861819

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '7cb861da5064'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(table_name: str) -> bool:
    return table_name in sa.inspect(op.get_bind()).get_table_names()


def _has_column(table_name: str, column_name: str) -> bool:
    if not _has_table(table_name):
        return False
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(column["name"] == column_name for column in columns)


def _has_index(table_name: str, index_name: str) -> bool:
    if not _has_table(table_name):
        return False
    indexes = sa.inspect(op.get_bind()).get_indexes(table_name)
    return any(index["name"] == index_name for index in indexes)


def upgrade() -> None:
    if not _has_table('documents'):
        op.create_table('documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=False),
        sa.Column('file_type', sa.String(), nullable=False),
        sa.Column('course_id', sa.UUID(), nullable=True),
        sa.Column('chroma_key', sa.String(), nullable=False),
        sa.Column('status', sa.String(), server_default='processing', nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
        sa.Column('uploaded_by', sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
    if not _has_index('documents', op.f('ix_documents_id')):
        op.create_index(op.f('ix_documents_id'), 'documents', ['id'], unique=False)

    if not _has_table('quiz_attempts'):
        op.create_table('quiz_attempts',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('trainee_id', sa.UUID(), nullable=False),
        sa.Column('questions', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('answers', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('wrong_topics', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], ),
        sa.ForeignKeyConstraint(['trainee_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
    if not _has_index('quiz_attempts', op.f('ix_quiz_attempts_id')):
        op.create_index(op.f('ix_quiz_attempts_id'), 'quiz_attempts', ['id'], unique=False)
    if not _has_index('quiz_attempts', op.f('ix_quiz_attempts_session_id')):
        op.create_index(op.f('ix_quiz_attempts_session_id'), 'quiz_attempts', ['session_id'], unique=False)

    if not _has_column('courses', 'enabled_modes'):
        op.add_column('courses', sa.Column('enabled_modes', postgresql.ARRAY(sa.String()), server_default='{classic}', nullable=True))
    if not _has_column('sessions', 'session_type'):
        op.add_column('sessions', sa.Column('session_type', sa.String(), server_default='classic', nullable=True))
    if not _has_column('sessions', 'target_duration_mins'):
        op.add_column('sessions', sa.Column('target_duration_mins', sa.Integer(), nullable=True))
    if not _has_column('sessions', 'qa_enabled'):
        op.add_column('sessions', sa.Column('qa_enabled', sa.Boolean(), server_default='false', nullable=True))
    if not _has_column('sessions', 'quiz_enabled'):
        op.add_column('sessions', sa.Column('quiz_enabled', sa.Boolean(), server_default='true', nullable=True))
    if not _has_column('sessions', 'admin_instructions'):
        op.add_column('sessions', sa.Column('admin_instructions', sa.Text(), nullable=True))


def downgrade() -> None:
    if _has_column('sessions', 'admin_instructions'):
        op.drop_column('sessions', 'admin_instructions')
    if _has_column('sessions', 'quiz_enabled'):
        op.drop_column('sessions', 'quiz_enabled')
    if _has_column('sessions', 'qa_enabled'):
        op.drop_column('sessions', 'qa_enabled')
    if _has_column('sessions', 'target_duration_mins'):
        op.drop_column('sessions', 'target_duration_mins')
    if _has_column('sessions', 'session_type'):
        op.drop_column('sessions', 'session_type')
    if _has_column('courses', 'enabled_modes'):
        op.drop_column('courses', 'enabled_modes')
    if _has_index('quiz_attempts', op.f('ix_quiz_attempts_session_id')):
        op.drop_index(op.f('ix_quiz_attempts_session_id'), table_name='quiz_attempts')
    if _has_index('quiz_attempts', op.f('ix_quiz_attempts_id')):
        op.drop_index(op.f('ix_quiz_attempts_id'), table_name='quiz_attempts')
    if _has_table('quiz_attempts'):
        op.drop_table('quiz_attempts')
    if _has_index('documents', op.f('ix_documents_id')):
        op.drop_index(op.f('ix_documents_id'), table_name='documents')
    if _has_table('documents'):
        op.drop_table('documents')
