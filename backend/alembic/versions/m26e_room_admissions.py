"""Add admission requests for private video rooms."""

import sqlalchemy as sa
from alembic import op

revision = 'm26e_room_admissions'
down_revision = 'l26d_room_moderation'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'room_admissions',
        sa.Column('room_id', sa.String(36), sa.ForeignKey('call_rooms.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('client_id', sa.String(36), nullable=False),
        sa.Column('status', sa.String(8), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('room_id', 'client_id', name='uq_room_admission_client'),
    )
    op.create_index('ix_room_admissions_user_id', 'room_admissions', ['user_id'])


def downgrade():
    op.drop_table('room_admissions')
