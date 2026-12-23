"""In-app notifications and account preferences."""
from alembic import op
import sqlalchemy as sa

revision = 'o26g_notifications'
down_revision = 'n26f_friends'
branch_labels = None
depends_on = None


def user_column(name, primary_key=False):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'),
                     primary_key=primary_key, nullable=False)


def upgrade():
    op.create_table('notification_preferences', user_column('user_id', True),
                    *[sa.Column(k, sa.Boolean(), nullable=False, server_default='1')
                      for k in ('room', 'request', 'accepted', 'message')])
    op.create_table('notifications', sa.Column('id', sa.Integer(), primary_key=True),
                    user_column('recipient_id'), user_column('actor_id'),
                    sa.Column('kind', sa.String(12), nullable=False),
                    sa.Column('room_id', sa.String(36), sa.ForeignKey('call_rooms.id', ondelete='CASCADE')),
                    sa.Column('created_at', sa.DateTime(), nullable=False),
                    sa.Column('is_read', sa.Boolean(), nullable=False, server_default='0'))
    op.create_index('ix_notice_feed', 'notifications', ['recipient_id', 'id'])
    op.create_index('ix_notice_pair', 'notifications', ['recipient_id', 'actor_id', 'kind'])


def downgrade():
    op.drop_table('notifications')
    op.drop_table('notification_preferences')
