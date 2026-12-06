"""Step 10 (ML-1): task hashtags and task status history.

  * tags                — hashtags of a project (#docker, #api ...), name is normalized (lowercase, no '#')
  * task_tags           — task <-> tag (many-to-many)
  * task_status_events  — who moved a task from which status to which and when

Existing tasks get history rows that can be restored honestly:
creation (NULL -> todo at created_at) and, for finished tasks, the move to done at completed_at.
The time a task went to in_progress is unknown for old tasks, so it is not invented.

Revision ID: c4d5e6f7a8b9
Revises: b7c1e2d3f4a5
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'c4d5e6f7a8b9'
down_revision = 'b7c1e2d3f4a5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'tags',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=30), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('project_id', 'name', name='uq_tag_project_name'),
    )
    op.create_table(
        'task_tags',
        sa.Column('task_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('tasks.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('tag_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True),
    )
    op.create_index('ix_task_tags_tag_id', 'task_tags', ['tag_id'])
    op.create_table(
        'task_status_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('task_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('from_status', sa.String(length=20), nullable=True),
        sa.Column('to_status', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_task_status_events_task_id', 'task_status_events', ['task_id'])

    # history for tasks that already exist (only what is really known)
    op.execute("""
        INSERT INTO task_status_events (id, task_id, user_id, from_status, to_status, created_at)
        SELECT gen_random_uuid(), id, created_by, NULL, 'todo', created_at FROM tasks
    """)
    op.execute("""
        INSERT INTO task_status_events (id, task_id, user_id, from_status, to_status, created_at)
        SELECT gen_random_uuid(), id, NULL, 'todo', 'done', completed_at
        FROM tasks WHERE status = 'done' AND completed_at IS NOT NULL
    """)


def downgrade():
    op.drop_index('ix_task_status_events_task_id', table_name='task_status_events')
    op.drop_table('task_status_events')
    op.drop_index('ix_task_tags_tag_id', table_name='task_tags')
    op.drop_table('task_tags')
    op.drop_table('tags')
