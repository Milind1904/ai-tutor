"""add youtube sessions

Revision ID: a1b2c3d4e5f6
Revises: 67e09032f4f1
Create Date: 2026-04-27

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '67e09032f4f1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    if 'youtube_sessions' not in tables:
        op.create_table(
            'youtube_sessions',
            sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column('youtube_url', sa.String(), nullable=False),
            sa.Column('video_id', sa.String(), nullable=False),
            sa.Column('title', sa.String(), nullable=True),
            sa.Column('transcript_text_id', sa.String(), nullable=True),
            sa.Column('status', sa.String(), nullable=True, server_default='processing'),
            sa.Column('created_at', sa.DateTime(), nullable=True, server_default=sa.text('now()')),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
            sa.PrimaryKeyConstraint('id'),
        )

    existing_indexes = [i['name'] for i in insp.get_indexes('youtube_sessions')] if 'youtube_sessions' in tables else []
    if 'ix_youtube_sessions_id' not in existing_indexes:
        op.create_index('ix_youtube_sessions_id', 'youtube_sessions', ['id'])

    ch_cols = [c['name'] for c in insp.get_columns('chat_history')]
    session_id_col = next(c for c in insp.get_columns('chat_history') if c['name'] == 'session_id')
    if not session_id_col.get('nullable', False):
        op.alter_column('chat_history', 'session_id', existing_type=postgresql.UUID(as_uuid=True), nullable=True)

    if 'youtube_session_id' not in ch_cols:
        op.add_column('chat_history',
            sa.Column('youtube_session_id', postgresql.UUID(as_uuid=True), nullable=True)
        )

    fk_names = [fk['name'] for fk in insp.get_foreign_keys('chat_history')]
    if 'fk_chat_history_youtube_session' not in fk_names:
        op.create_foreign_key(
            'fk_chat_history_youtube_session',
            'chat_history', 'youtube_sessions',
            ['youtube_session_id'], ['id']
        )


def downgrade() -> None:
    op.drop_constraint('fk_chat_history_youtube_session', 'chat_history', type_='foreignkey')
    op.drop_column('chat_history', 'youtube_session_id')
    op.alter_column('chat_history', 'session_id', existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.drop_index('ix_youtube_sessions_id', table_name='youtube_sessions')
    op.drop_table('youtube_sessions')
