"""Private, consent-based contacts and direct messages."""
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, or_, select

from app.auth import CurrentUser
from app.dependencies import Db
from app.friend_models import ContactBlock, DirectMessage, Friendship
from app.models import User
from app.notification_models import clear_pair, notify_contact
from app.room_models import RoomParticipant
from app.rooms import RoomWriter, lock_room, member_for, utcnow

router = APIRouter(prefix='/api/v1/friends', tags=['friends'])


class RoomInvite(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    client_id: UUID
    target_id: UUID


class FriendDecision(BaseModel):
    action: Literal['accept', 'decline', 'cancel']


class MessageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    kind: Literal['text', 'review'] = 'text'
    body: str = Field(default='', max_length=2000)


def pair_for(user_id: int, other_id: int) -> tuple[int, int]:
    if user_id == other_id or not 0 < other_id <= 2_147_483_647:
        raise HTTPException(400, 'Tài khoản liên hệ không hợp lệ.')
    return min(user_id, other_id), max(user_id, other_id)


def lock_pair(db, pair):
    for user_id in pair:
        if db.scalar(select(User.id).where(User.id == user_id).with_for_update()) is None:
            raise HTTPException(404, 'Không tìm thấy tài khoản liên hệ.')


def is_blocked(db, pair, *, write=False):
    first, second = pair
    query = select(ContactBlock).where(or_(
        (ContactBlock.blocker_id == first) & (ContactBlock.blocked_id == second),
        (ContactBlock.blocker_id == second) & (ContactBlock.blocked_id == first),
    ))
    return db.scalars(query.with_for_update() if write else query).first() is not None


def require_friendship(db, pair, *, write=False):
    relation = db.get(Friendship, pair, with_for_update=write)
    if not relation or relation.status != 'accepted' or is_blocked(db, pair, write=write):
        raise HTTPException(403, 'Cuộc trò chuyện không khả dụng.')


def contact(user):
    return {'id': user.id, 'display_name': user.display_name, 'avatar_url': user.avatar_url}


def message(row, user_id):
    return {'id': row.id, 'own': row.sender_id == user_id, 'kind': row.kind, 'body': row.body}


@router.get('')
def contacts(db: Db, user: CurrentUser, response: Response):
    other_id = case((Friendship.first_id == user.id, Friendship.second_id), else_=Friendship.first_id)
    rows = db.execute(select(Friendship, User).join(User, User.id == other_id)
        .where(or_(Friendship.first_id == user.id, Friendship.second_id == user.id),
               Friendship.status.in_(('pending', 'accepted')))
        .order_by(Friendship.updated_at.desc(), User.id)).all()
    blocked = db.scalars(select(User).join(ContactBlock, ContactBlock.blocked_id == User.id)
        .where(ContactBlock.blocker_id == user.id).order_by(User.display_name, User.id)).all()
    response.headers['Cache-Control'] = 'no-store'
    return {
        'friends': [contact(other) for relation, other in rows if relation.status == 'accepted'],
        'incoming': [contact(other) for relation, other in rows if relation.status == 'pending' and relation.requester_id != user.id],
        'outgoing': [contact(other) for relation, other in rows if relation.status == 'pending' and relation.requester_id == user.id],
        'blocked': [contact(other) for other in blocked],
    }


@router.post('/invite')
def invite_from_room(payload: RoomInvite, db: Db, user: RoomWriter):
    now = utcnow()
    room = lock_room(db, payload.code, now)
    member_for(db, room, user, payload.client_id)
    target = db.get(RoomParticipant, str(payload.target_id))
    if not target or target.room_id != room.id:
        raise HTTPException(404, 'Thành viên đã rời phòng.')
    pair = pair_for(user.id, target.user_id)
    lock_pair(db, pair)
    if is_blocked(db, pair, write=True):
        raise HTTPException(403, 'Hiện không thể gửi lời mời kết bạn.')
    relation = db.get(Friendship, pair, with_for_update=True)
    if relation and relation.status in ('accepted', 'pending'):
        if relation.status == 'pending' and relation.requester_id != user.id:
            raise HTTPException(409, 'Người này đã gửi lời mời cho bạn. Mở mục Bạn bè để trả lời.')
        return {'status': relation.status}
    if relation and relation.updated_at > now - timedelta(days=1):
        raise HTTPException(429, 'Bạn có thể gửi lại lời mời sau 24 giờ.')
    if not relation:
        relation = Friendship(first_id=pair[0], second_id=pair[1])
        db.add(relation)
    relation.requester_id, relation.status, relation.updated_at = user.id, 'pending', now
    notify_contact(db, target.user_id, user.id, 'request', now)
    db.commit()
    return {'status': 'pending'}


@router.post('/{other_id}/decision', status_code=204)
def decide(other_id: int, payload: FriendDecision, db: Db, user: RoomWriter):
    pair = pair_for(user.id, other_id)
    lock_pair(db, pair)
    relation = db.get(Friendship, pair, with_for_update=True)
    if not relation or relation.status != 'pending':
        raise HTTPException(404, 'Lời mời không còn hiệu lực.')
    if (relation.requester_id == user.id) != (payload.action == 'cancel'):
        raise HTTPException(403, 'Bạn không thể thực hiện thao tác này với lời mời.')
    clear_pair(db, user.id, other_id, 'request')
    if payload.action == 'accept':
        notify_contact(db, other_id, user.id, 'accepted', utcnow())
    if payload.action == 'cancel':
        db.delete(relation)
    else:
        relation.status = 'accepted' if payload.action == 'accept' else 'declined'
        relation.updated_at = utcnow()
    db.commit()


@router.post('/{other_id}/block', status_code=204)
def block(other_id: int, db: Db, user: RoomWriter):
    pair = pair_for(user.id, other_id)
    lock_pair(db, pair)
    existing = db.get(ContactBlock, (user.id, other_id), with_for_update=True)
    relation = db.get(Friendship, pair, with_for_update=True)
    if not existing and not relation:
        raise HTTPException(404, 'Không tìm thấy liên hệ.')
    if not existing:
        db.add(ContactBlock(blocker_id=user.id, blocked_id=other_id))
    if relation:
        db.delete(relation)
    clear_pair(db, user.id, other_id)
    db.commit()


@router.delete('/{other_id}/block', status_code=204)
def unblock(other_id: int, db: Db, user: RoomWriter):
    pair = pair_for(user.id, other_id)
    lock_pair(db, pair)
    existing = db.get(ContactBlock, (user.id, other_id), with_for_update=True)
    if existing:
        db.delete(existing)
    db.commit()


@router.get('/{other_id}/messages')
def read_messages(other_id: int, db: Db, user: CurrentUser, response: Response,
                  before: int | None = Query(default=None, ge=1, le=2_147_483_647),
                  after: int | None = Query(default=None, ge=0, le=2_147_483_647)):
    pair = pair_for(user.id, other_id)
    require_friendship(db, pair)
    query = select(DirectMessage).where(DirectMessage.first_id == pair[0], DirectMessage.second_id == pair[1])
    if after is not None:
        query = query.where(DirectMessage.id > after).order_by(DirectMessage.id)
    else:
        if before is not None:
            query = query.where(DirectMessage.id < before)
        query = query.order_by(DirectMessage.id.desc())
    rows = db.scalars(query.limit(51)).all()
    response.headers['Cache-Control'] = 'no-store'
    items = rows[:50] if after is not None else reversed(rows[:50])
    return {'items': [message(row, user.id) for row in items], 'has_more': len(rows) > 50}


@router.post('/{other_id}/messages', status_code=201)
def send_message(other_id: int, payload: MessageInput, db: Db, user: RoomWriter, response: Response):
    pair = pair_for(user.id, other_id)
    lock_pair(db, pair)
    require_friendship(db, pair, write=True)
    if payload.kind == 'text' and not payload.body:
        raise HTTPException(422, 'Hãy nhập nội dung tin nhắn.')
    now = utcnow()
    recent = db.scalar(select(func.count()).select_from(DirectMessage)
        .where(DirectMessage.sender_id == user.id, DirectMessage.created_at > now - timedelta(minutes=1)))
    if recent >= 30:
        raise HTTPException(429, 'Bạn gửi tin nhắn quá nhanh. Hãy thử lại sau một phút.')
    row = DirectMessage(first_id=pair[0], second_id=pair[1], sender_id=user.id,
        kind=payload.kind, body='/on-tap' if payload.kind == 'review' else payload.body, created_at=now)
    db.add(row)
    notify_contact(db, other_id, user.id, 'message', now)
    db.flush()
    result = message(row, user.id)
    db.commit()
    response.headers['Cache-Control'] = 'no-store'
    return result
