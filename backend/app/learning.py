"""Account-owned lesson progress and personal review results."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth import CurrentUser
from app.dependencies import Db
from app.models import Course, Lesson, LessonProgress, ReviewResult
from app.profile import ProfileWriter

router = APIRouter(prefix='/api/v1/learning', tags=['learning'])


class ReviewResultInput(BaseModel):
    mode: Literal['blocks', 'match', 'blast']
    score: int = Field(ge=0, le=1_000_000)
    correct: int = Field(ge=0, le=100_000)
    mistakes: int = Field(ge=0, le=100_000)
    seconds: int = Field(ge=0, le=2_147_483_647)


def published_lessons():
    return select(Lesson.id).join(Course, Lesson.course_id == Course.id).where(
        Lesson.is_published.is_(True), Course.is_published.is_(True),
    )


@router.get('/progress')
def get_progress(user: CurrentUser, db: Db, response: Response):
    response.headers['Cache-Control'] = 'private, no-store'
    published = published_lessons().subquery()
    completed = db.scalars(select(LessonProgress.lesson_id).join(
        published, published.c.id == LessonProgress.lesson_id,
    ).where(LessonProgress.user_id == user.id, LessonProgress.completed_at.is_not(None))).all()
    total = db.scalar(select(func.count()).select_from(published))
    return {'completed_lesson_ids': completed, 'total_lessons': total}


@router.put('/lessons/{lesson_id}/completion', status_code=204)
def complete_lesson(lesson_id: int, user: ProfileWriter, db: Db):
    if db.scalar(published_lessons().where(Lesson.id == lesson_id)) is None:
        raise HTTPException(status_code=404, detail='Không tìm thấy bài học.')
    key = (user.id, lesson_id)
    progress = db.get(LessonProgress, key)
    if progress is None:
        progress = LessonProgress(user_id=user.id, lesson_id=lesson_id)
        db.add(progress)
    if progress.completed_at is None:
        progress.completed_at = func.now()
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            current = db.get(LessonProgress, key)
            if current is None or current.completed_at is None:
                raise


@router.get('/review-results', response_model=list[ReviewResultInput])
def get_review_results(user: CurrentUser, db: Db, response: Response):
    response.headers['Cache-Control'] = 'private, no-store'
    return db.scalars(select(ReviewResult).where(ReviewResult.user_id == user.id)
                      .order_by(ReviewResult.completed_at.desc(), ReviewResult.round_id.desc()).limit(10)).all()


@router.put('/review-results/{round_id}', status_code=204)
def save_review_result(round_id: UUID, payload: ReviewResultInput, user: ProfileWriter, db: Db):
    key = (user.id, str(round_id))
    if db.get(ReviewResult, key) is not None:
        return
    db.add(ReviewResult(user_id=user.id, round_id=str(round_id), **payload.model_dump()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(ReviewResult, key) is None:
            raise
