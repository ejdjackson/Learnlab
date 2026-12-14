"""activity log

Revision ID: a3f9c2d1e7b4
Revises: 68c1c0d49f7f
Create Date: 2026-12-14 14:30:00

"""
from alembic import op
import sqlalchemy as sa


revision = 'a3f9c2d1e7b4'
down_revision = '68c1c0d49f7f'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('activity',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=200), nullable=False),
    sa.Column('old_value', sa.Text(), nullable=True),
    sa.Column('new_value', sa.Text(), nullable=False),
    sa.Column('at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_activity_user_at', 'activity', ['user_id', 'at'], unique=False)


def downgrade():
    op.drop_index('ix_activity_user_at', table_name='activity')
    op.drop_table('activity')
