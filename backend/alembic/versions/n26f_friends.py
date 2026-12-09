"""Add friend requests, contact blocks and direct messages."""

import sqlalchemy as sa
from alembic import op

revision = 'n26f_friends'
down_revision = 'm26e_room_admissions'
branch_labels = None
depends_on = None


def user_column(name, *, primary_key=False):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'),
                     primary_key=primary_key, nullable=False)


def upgrade():
    op.create_table('friendships', user_column('first_id', primary_key=True),
                    user_column('second_id', primary_key=True),
                    sa.Column('requester_id', sa.Integer(), nullable=False),
                    sa.Column('status', sa.String(8), nullable=False),
                    sa.Column('updated_at', sa.DateTime(), nullable=False))
    op.create_index('ix_friendships_second_id', 'friendships', ['second_id'])
    op.create_table('contact_blocks', user_column('blocker_id', primary_key=True),
                    user_column('blocked_id', primary_key=True))
    op.create_index('ix_contact_blocks_blocked_id', 'contact_blocks', ['blocked_id'])
    op.create_table('direct_messages', sa.Column('id', sa.Integer(), primary_key=True),
                    user_column('first_id'), user_column('second_id'),
                    sa.Column('sender_id', sa.Integer(), nullable=False),
                    sa.Column('kind', sa.String(8), nullable=False),
                    sa.Column('body', sa.Text(), nullable=False),
                    sa.Column('created_at', sa.DateTime(), nullable=False))
    op.create_index('ix_direct_messages_second_id', 'direct_messages', ['second_id'])
    op.create_index('ix_direct_messages_pair', 'direct_messages', ['first_id', 'second_id', 'id'])
    op.create_index('ix_direct_messages_sender_time', 'direct_messages', ['sender_id', 'created_at'])


def downgrade():
    op.drop_table('direct_messages')
    op.drop_table('contact_blocks')
    op.drop_table('friendships')
