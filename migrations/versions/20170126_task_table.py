"""Create task table

Revision ID: 20170126_task_table
Revises:
Create Date: 2017-01-26

This migration creates the task table with UUID primary key, title, description,
status, and expiration_date columns. It also creates the uuid-ossp extension
for UUID generation.

This migration corresponds to TypeORM migration 1706392503955-task-table.ts
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20170126_task_table'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Create UUID extension if it doesn't exist
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";')

    # Create task table
    op.create_table(
        'task',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('title', sa.String(length=256), nullable=False),
        sa.Column('description', sa.String(length=512), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default="'TO_DO'"),
        sa.Column('expiration_date', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id', name='task_pk')
    )


def downgrade():
    op.drop_table('task')
