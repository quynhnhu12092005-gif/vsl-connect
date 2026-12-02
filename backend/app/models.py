from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint, false, func, text, true as sa_true
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    gender: Mapped[str | None] = mapped_column(String(20))
    phone_number: Mapped[str | None] = mapped_column(String(20))
    google_email: Mapped[str | None] = mapped_column(String(320))
    password_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa_true())
    avatar_image: Mapped[bytes | None] = mapped_column(LargeBinary(length=65535), deferred=True)
    avatar_version: Mapped[str | None] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(20), server_default='learner')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (CheckConstraint("role IN ('learner', 'admin')", name='ck_users_role'),)

    @property
    def is_google_linked(self) -> bool:
        return bool(self.google_sub)

    @property
    def avatar_url(self) -> str | None:
        return f'/api/v1/profile/avatar/{self.id}?v={self.avatar_version}' if self.avatar_version else None


class AccountVerification(Base):
    __tablename__ = 'account_verifications'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    purpose: Mapped[str] = mapped_column(String(24))
    recipient_hash: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text)
    code_hash: Mapped[str] = mapped_column(String(64))
    second_code_hash: Mapped[str | None] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    send_count: Mapped[int] = mapped_column(Integer, default=1)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)


class AdminAuditLog(Base):
    __tablename__ = 'admin_audit_logs'
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int] = mapped_column(Integer, index=True)
    actor_name: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(16))
    resource_type: Mapped[str] = mapped_column(String(32), index=True)
    resource_id: Mapped[int] = mapped_column(Integer)
    resource_label: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    __table_args__ = (CheckConstraint("action IN ('created', 'updated', 'deleted')", name='ck_admin_audit_action'),)


class SeasonalAppearance(Base):
    __tablename__ = 'seasonal_appearance'
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    winter_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)


class Course(Base):
    __tablename__ = 'courses'
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default='', server_default=text("('')"))
    difficulty: Mapped[str] = mapped_column(String(40))
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=false(), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Lesson(Base):
    __tablename__ = 'lessons'
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey('courses.id', ondelete='RESTRICT'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default='', server_default=text("('')"))
    position: Mapped[int] = mapped_column(Integer)
    video_url: Mapped[str | None] = mapped_column(String(2048))
    captions_url: Mapped[str | None] = mapped_column(String(2048))
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=false())
    __table_args__ = (UniqueConstraint('course_id', 'position', name='uq_lesson_course_position'), CheckConstraint('position > 0', name='ck_lesson_position'))


class Sign(Base):
    __tablename__ = 'signs'
    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(200), index=True)
    topic: Mapped[str] = mapped_column(String(120), index=True)
    region: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default='', server_default=text("('')"))
    video_url: Mapped[str | None] = mapped_column(String(2048))
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=false(), index=True)


class LessonSign(Base):
    __tablename__ = 'lesson_signs'
    lesson_id: Mapped[int] = mapped_column(ForeignKey('lessons.id', ondelete='RESTRICT'), primary_key=True)
    sign_id: Mapped[int] = mapped_column(ForeignKey('signs.id', ondelete='RESTRICT'), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint('lesson_id', 'position', name='uq_lesson_sign_position'), CheckConstraint('position > 0', name='ck_lesson_sign_position'))


class Enrollment(Base):
    __tablename__ = 'enrollments'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey('courses.id', ondelete='RESTRICT'), primary_key=True, index=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LessonProgress(Base):
    __tablename__ = 'lesson_progress'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey('lessons.id', ondelete='RESTRICT'), primary_key=True, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Quiz(Base):
    __tablename__ = 'quizzes'
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey('lessons.id', ondelete='RESTRICT'), index=True)
    title: Mapped[str] = mapped_column(String(200))
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=false())


class QuizQuestion(Base):
    __tablename__ = 'quiz_questions'
    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey('quizzes.id', ondelete='RESTRICT'), index=True)
    prompt: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint('quiz_id', 'position', name='uq_quiz_question_position'), CheckConstraint('position > 0', name='ck_quiz_question_position'))


class QuizOption(Base):
    __tablename__ = 'quiz_options'
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey('quiz_questions.id', ondelete='RESTRICT'), index=True)
    text: Mapped[str] = mapped_column(Text)
    is_correct: Mapped[bool] = mapped_column(Boolean, server_default=false())


class QuizAttempt(Base):
    __tablename__ = 'quiz_attempts'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), index=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey('quizzes.id', ondelete='RESTRICT'), index=True)
    score: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (CheckConstraint('score >= 0 AND score <= 100', name='ck_quiz_attempt_score'),)


class ReviewResult(Base):
    __tablename__ = 'review_results'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    round_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    mode: Mapped[str] = mapped_column(String(8))
    score: Mapped[int]
    correct: Mapped[int]
    mistakes: Mapped[int]
    seconds: Mapped[int]
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReviewSchedule(Base):
    __tablename__ = 'review_schedules'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='RESTRICT'), primary_key=True)
    sign_id: Mapped[int] = mapped_column(ForeignKey('signs.id', ondelete='RESTRICT'), primary_key=True, index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    interval_days: Mapped[int] = mapped_column(Integer, server_default='0')
    __table_args__ = (CheckConstraint('interval_days >= 0', name='ck_review_interval'),)
