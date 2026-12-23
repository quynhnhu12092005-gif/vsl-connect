"""Inbox metadata only. No copies of private message content."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, case, delete, insert, literal, or_, select
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.friend_models import Friendship, ContactBlock


class Preferences(Base):
    __tablename__ = 'notification_preferences'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    room: Mapped[bool] = mapped_column(Boolean, server_default='1')
    request: Mapped[bool] = mapped_column(Boolean, server_default='1')
    accepted: Mapped[bool] = mapped_column(Boolean, server_default='1')
    message: Mapped[bool] = mapped_column(Boolean, server_default='1')


class Notice(Base):
    __tablename__ = 'notifications'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    kind: Mapped[str] = mapped_column(String(12))
    room_id: Mapped[str | None] = mapped_column(ForeignKey('call_rooms.id', ondelete='CASCADE'))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    is_read: Mapped[bool] = mapped_column(Boolean, server_default='0')
    __table_args__ = (Index('ix_notice_feed', 'recipient_id', 'id'),
                      Index('ix_notice_pair', 'recipient_id', 'actor_id', 'kind'))


def clear_pair(db, first, second, kind=None):
    query = delete(Notice).where(or_(
        (Notice.recipient_id == first) & (Notice.actor_id == second),
        (Notice.recipient_id == second) & (Notice.actor_id == first)))
    db.execute(query.where(Notice.kind == kind) if kind else query)


def notify_contact(db, recipient, actor, kind, now):
    # Callers hold the pair lock. Keep a single latest entry per conversation.
    if kind == 'message':
        db.execute(delete(Notice).where(Notice.recipient_id == recipient,
            Notice.actor_id == actor, Notice.kind == kind))
    prefs = db.get(Preferences, recipient)
    if prefs is None or getattr(prefs, kind):
        db.add(Notice(recipient_id=recipient, actor_id=actor, kind=kind, created_at=now))


def not_blocked(first, second):
    return ~select(ContactBlock.blocker_id).where(or_(
        (ContactBlock.blocker_id == first) & (ContactBlock.blocked_id == second),
        (ContactBlock.blocker_id == second) & (ContactBlock.blocked_id == first))).exists()


def notify_room(db, room):
    if not room.is_public:
        return
    actor = room.creator_id
    other = case((Friendship.first_id == actor, Friendship.second_id), else_=Friendship.first_id)
    recipients = (select(other, literal(actor), literal('room'), literal(room.id), literal(room.created_at))
        .select_from(Friendship).outerjoin(Preferences, Preferences.user_id == other)
        .where(or_(Friendship.first_id == actor, Friendship.second_id == actor),
               Friendship.status == 'accepted', other != actor, not_blocked(actor, other),
               or_(Preferences.user_id.is_(None), Preferences.room.is_(True))))
    db.execute(insert(Notice.__table__).from_select(
        ['recipient_id', 'actor_id', 'kind', 'room_id', 'created_at'], recipients))
