"""Save personal results for the review games."""

import sqlalchemy as sa
from alembic import op

revision = 'k26c_review_results'
down_revision = 'j26b_drop_sign_source'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'review_results',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('round_id', sa.String(36), primary_key=True),
        sa.Column('mode', sa.String(8), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('correct', sa.Integer(), nullable=False),
        sa.Column('mistakes', sa.Integer(), nullable=False),
        sa.Column('seconds', sa.Integer(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade():
    op.drop_table('review_results')
