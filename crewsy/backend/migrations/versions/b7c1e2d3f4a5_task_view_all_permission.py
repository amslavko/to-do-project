"""Step 9: new permission "task.view_all".

Tasks are no longer visible to every project member. Existing default roles
that should keep seeing everything get the new permission:
  * project roles "Creator" and "Admin"  -> all tasks of the project
  * group role "Admin"                   -> all tasks of its group

Revision ID: b7c1e2d3f4a5
Revises: 932b9436a48e
"""
from alembic import op

revision = 'b7c1e2d3f4a5'
down_revision = '932b9436a48e'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        UPDATE project_roles
        SET permissions = permissions || '["task.view_all"]'::jsonb
        WHERE lower(name) IN ('creator', 'admin')
          AND NOT permissions ? 'task.view_all'
    """)
    op.execute("""
        UPDATE group_roles
        SET permissions = permissions || '["task.view_all"]'::jsonb
        WHERE lower(name) = 'admin'
          AND NOT permissions ? 'task.view_all'
    """)


def downgrade():
    op.execute("UPDATE project_roles SET permissions = permissions - 'task.view_all'")
    op.execute("UPDATE group_roles SET permissions = permissions - 'task.view_all'")
