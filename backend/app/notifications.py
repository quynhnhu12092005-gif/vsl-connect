"""Account-scoped in-app notifications."""
from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import delete, func, or_, select, update

from app.auth import CurrentUser
from app.dependencies import Db
from app.models import User
from app.notification_models import Notice, Preferences, not_blocked
from app.room_models import CallRoom, RoomParticipant, RoomRemoval
from app.rooms import RoomWriter, MAX_MEMBERS, utcnow

router = APIRouter(prefix='/api/v1/notifications', tags=['notifications'])


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid', from_attributes=True)
    room: StrictBool = True
    request: StrictBool = True
    accepted: StrictBool = True
    message: StrictBool = True


class ReadInput(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=50)


@router.get('')
def inbox(db: Db, user: CurrentUser, response: Response):
    response.headers['Cache-Control'] = 'private, no-store'
    now = utcnow()
    prefs = db.get(Preferences, user.id)
    settings = Settings.model_validate(prefs) if prefs else Settings()
    visible = [k for k, enabled in settings.model_dump().items() if enabled]
    members = (select(func.count()).select_from(RoomParticipant)
               .where(RoomParticipant.room_id == CallRoom.id, RoomParticipant.expires_at > now)
               .correlate(CallRoom).scalar_subquery())
    removed = select(RoomRemoval.room_id).where(RoomRemoval.room_id == CallRoom.id,
                                                RoomRemoval.user_id == user.id).exists()
    joined = select(RoomParticipant.id).where(RoomParticipant.room_id == CallRoom.id,
        RoomParticipant.user_id == user.id, RoomParticipant.expires_at > now).exists()
    query = (select(Notice, User.display_name, CallRoom, members)
        .join(User, User.id == Notice.actor_id)
        .outerjoin(CallRoom, CallRoom.id == Notice.room_id)
        .where(Notice.recipient_id == user.id, Notice.kind.in_(visible),
               not_blocked(user.id, Notice.actor_id),
               or_(Notice.kind != 'room', (CallRoom.is_public.is_(True) &
                   (CallRoom.expires_at > now) & ~removed & ~joined & (members > 0))))
        .order_by(Notice.id.desc()).limit(50))
    items = []
    for row, name, room, count in db.execute(query):
        items.append(dict(id=row.id, kind=row.kind, actor_id=row.actor_id, name=name,
            created_at=row.created_at.isoformat() + 'Z', is_read=row.is_read,
            room=dict(code=room.code, title=room.title, count=count, capacity=MAX_MEMBERS,
                      locked=room.is_locked) if room else None))
    return {'settings': settings, 'items': items}


@router.post('/read', status_code=204)
def mark_read(payload: ReadInput, db: Db, user: RoomWriter):
    db.execute(update(Notice).where(Notice.recipient_id == user.id,
                                  Notice.id.in_(payload.ids)).values(is_read=True))
    db.commit()


@router.put('/settings', response_model=Settings)
def save_settings(payload: Settings, db: Db, user: RoomWriter):
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    prefs = db.get(Preferences, user.id, with_for_update=True)
    if prefs is None:
        prefs = Preferences(user_id=user.id)
        db.add(prefs)
    for kind in payload.model_fields_set:
        enabled = getattr(payload, kind)
        setattr(prefs, kind, enabled)
        if not enabled:
            db.execute(delete(Notice).where(Notice.recipient_id == user.id, Notice.kind == kind))
    db.flush()
    result = Settings.model_validate(prefs)
    db.commit()
    return result
