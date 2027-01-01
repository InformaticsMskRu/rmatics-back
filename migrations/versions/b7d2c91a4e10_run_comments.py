"""run_comments table, replaces ejudge.mdl_run_comments

The rows are copied by migrations/migrate_run_comments.sql, which also creates the table if it is missing.

Revision ID: b7d2c91a4e10
Revises: f0c231b35250
Create Date: 2027-01-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


# revision identifiers, used by Alembic.
revision = 'b7d2c91a4e10'
down_revision = 'f0c231b35250'
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table('run_comments', schema='pynformatics'):
        return
    op.create_table(
        'run_comments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('date', sa.DateTime(), nullable=False),
        sa.Column('run_id', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('contest_id', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('author_user_id', sa.Integer(), nullable=False),
        sa.Column('lines', sa.Text(), nullable=False),
        sa.Column('comment', sa.Text(), nullable=False),
        sa.Column('is_read', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('py_run_id', mysql.BIGINT(unsigned=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('ix_run_comments_user', 'user_id', 'is_read', 'date'),
        sa.Index('ix_run_comments_author', 'author_user_id'),
        sa.Index('ix_run_comments_py_run_id', 'py_run_id'),
        schema='pynformatics',
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_auto_increment='100000',
    )


def downgrade():
    op.drop_table('run_comments', schema='pynformatics')
