"""Create user table

Revision ID: 20170131_user_table
Revises: 20170126_task_table
Create Date: 2017-01-31

This migration creates the user table with UUID primary key, username,
and password_hash columns. The username field has a unique constraint.

This migration corresponds to TypeORM migration 1706614677285-user-table.ts
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '20170131_user_table'
down_revision = '20170126_task_table'
branch_labels = None
depends_on = None


def upgrade():
    # Create user table
    op.create_table(
        'user',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, server_default=sa.text('uuid_generate_v4()')),
        sa.Column('username', sa.String(length=256), nullable=False),
        sa.Column('password_hash', sa.String(length=256), nullable=False),
        sa.PrimaryKeyConstraint('id', name='user_pk_id'),
        sa.UniqueConstraint('username', name='user_un_username')
    )


def downgrade():
    op.drop_table('user')
