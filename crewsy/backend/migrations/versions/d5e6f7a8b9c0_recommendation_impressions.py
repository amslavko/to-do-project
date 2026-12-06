"""Step 14 (ML-5): log of recommendation impressions.

  * recommendation_impressions — one row per person x task that was recommended to them:
    first/last time shown, how many times, position, reason kind and when the person took it.

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'd5e6f7a8b9c0'
down_revision = 'c4d5e6f7a8b9'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'recommendation_impressions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('project_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('task_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reason', sa.String(length=20), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('times_shown', sa.Integer(), nullable=False),
        sa.Column('first_shown_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_shown_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('taken_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('user_id', 'task_id', name='uq_recommendation_impression_user_task'),
    )
    op.create_index('ix_recommendation_impressions_project_id', 'recommendation_impressions', ['project_id'])
    op.create_index('ix_recommendation_impressions_task_id', 'recommendation_impressions', ['task_id'])


def downgrade():
    op.drop_index('ix_recommendation_impressions_task_id', table_name='recommendation_impressions')
    op.drop_index('ix_recommendation_impressions_project_id', table_name='recommendation_impressions')
    op.drop_table('recommendation_impressions')
