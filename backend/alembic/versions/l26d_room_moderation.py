"""Store room host, entry lock, and moderation state."""

import sqlalchemy as sa
from alembic import op

revision = 'l26d_room_moderation'
down_revision = 'k26c_review_results'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('call_rooms', sa.Column('host_participant_id', sa.String(36), nullable=True))
    op.add_column('call_rooms', sa.Column('is_locked', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('room_participants', sa.Column('microphone_locked', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        'room_removals',
        sa.Column('room_id', sa.String(36), sa.ForeignKey('call_rooms.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
    )
    op.create_index('ix_room_removals_user_id', 'room_removals', ['user_id'])


def downgrade():
    op.drop_table('room_removals')
    op.drop_column('room_participants', 'microphone_locked')
    op.drop_column('call_rooms', 'is_locked')
    op.drop_column('call_rooms', 'host_participant_id')
