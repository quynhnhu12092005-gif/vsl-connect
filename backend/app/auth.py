"""Session endpoints and dependencies shared by admin routes."""

import hmac
import os
import secrets
import time
from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import verification as codes
from app.dependencies import Db
from app.models import AccountVerification, SeasonalAppearance, User
from app.schemas import AuthSessionOut, LoginInput, RegistrationInput, SeasonalAppearanceOut, VerificationInput
from app.security import SESSION_TTL_SECONDS, create_session, credential_version, hash_password, read_session, renew_session, verify_password


router = APIRouter(prefix='/api/v1/auth', tags=['authentication'])
SESSION_COOKIE = 'vsl_session'
MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 5 * 60
_login_attempts: dict[str, list[float]] = defaultdict(list)
_registration_attempts: dict[str, list[float]] = defaultdict(list)


def get_current_user(request: Request, db: Db) -> User:
    try:
        claims = read_session(request.cookies.get(SESSION_COOKIE))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail='Xác thực chưa được cấu hình.') from exc
    if not claims:
        raise HTTPException(status_code=401, detail='Bạn cần đăng nhập để tiếp tục.', headers={'Cache-Control': 'private, no-store'})
    user = db.get(User, claims['sub'])
    if not user or not hmac.compare_digest(str(claims.get('credential_version', '')), credential_version(user.password_hash)):
        raise HTTPException(status_code=401, detail='Phiên đăng nhập không còn hợp lệ.', headers={'Cache-Control': 'private, no-store'})
    request.state.session_claims = claims
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != 'admin':
        raise HTTPException(status_code=403, detail='Bạn không có quyền quản trị.')
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def require_admin_write(request: Request, user: AdminUser) -> User:
    claims = request.state.session_claims
    csrf_token = request.headers.get('X-CSRF-Token')
    if not csrf_token or csrf_token != claims['csrf']:
        raise HTTPException(status_code=403, detail='Yêu cầu xác thực CSRF không hợp lệ.')
    return user


AdminWriter = Annotated[User, Depends(require_admin_write)]


def _set_verification_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        codes.COOKIE,
        token,
        max_age=600,
        httponly=True,
        secure=os.environ.get('AUTH_COOKIE_SECURE', 'false').lower() == 'true',
        samesite='lax',
        path=codes.COOKIE_PATH,
    )
    response.headers['Cache-Control'] = 'no-store'


def _registration_challenge(row: AccountVerification, token: str, details: dict) -> dict:
    return {
        'detail': 'Đã gửi mã xác thực đến email đăng ký. Nhập mã để hoàn tất tạo tài khoản.',
        'email': codes.mask(details['email']),
        'csrf_token': codes.csrf_for(token),
        'expires_in': max(0, int((row.expires_at - codes.now()).total_seconds())),
        'resend_after': max(0, 60 - int((codes.now() - row.sent_at).total_seconds())),
    }


def _pending_registration(request: Request, db: Db, require_csrf: bool = False):
    row, token, details = codes.pending(db, request, require_csrf)
    if row.purpose != 'registration':
        raise HTTPException(status_code=400, detail='Yêu cầu xác thực đăng ký không hợp lệ.')
    return row, token, details


@router.post('/register', status_code=202)
def register(payload: RegistrationInput, request: Request, db: Db):
    client_key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    attempts = [attempt for attempt in _registration_attempts[client_key] if now - attempt < LOGIN_WINDOW_SECONDS]
    if len(attempts) >= MAX_LOGIN_ATTEMPTS:
        _registration_attempts[client_key] = attempts
        raise HTTPException(status_code=429, detail='Thử lại sau vài phút.')
    attempts.append(now)
    _registration_attempts[client_key] = attempts

    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail='Email này đã được sử dụng. Hãy đăng nhập hoặc dùng email khác.')

    token = codes.issue(
        db,
        'registration',
        payload.email,
        {'display_name': payload.display_name, 'password_hash': hash_password(payload.password)},
    )
    row = db.scalar(select(AccountVerification).where(AccountVerification.token_hash == codes.digest(token)))
    response = JSONResponse(_registration_challenge(row, token, {'email': payload.email}), status_code=202)
    _set_verification_cookie(response, token)
    return response


@router.get('/register/pending')
def registration_pending(request: Request, db: Db):
    row, token, details = _pending_registration(request, db)
    response = JSONResponse(_registration_challenge(row, token, details))
    response.headers['Cache-Control'] = 'no-store'
    return response


@router.post('/register/resend')
def resend_registration_code(request: Request, db: Db):
    row, token, details = _pending_registration(request, db, True)
    retry_after = max(0, 60 - int((codes.now() - row.sent_at).total_seconds()))
    if retry_after or row.send_count >= 3:
        raise HTTPException(
            status_code=429,
            detail='Chờ ít nhất 60 giây giữa các lần gửi; tối đa 3 lần gửi mỗi yêu cầu.',
            headers={'Retry-After': str(max(1, retry_after))},
        )
    code = f'{secrets.randbelow(1_000_000):06d}'
    row.code_hash = codes.digest(f'{token}:{code}')
    row.sent_at = codes.now()
    row.send_count += 1
    db.commit()
    try:
        codes.send_verification_email(details['email'], code)
    except HTTPException:
        row.consumed = True
        db.commit()
        raise
    return _registration_challenge(row, token, details)


@router.post('/register/cancel')
def cancel_registration(request: Request, db: Db):
    row, _, _ = _pending_registration(request, db, True)
    row.consumed = True
    db.commit()
    response = JSONResponse({'detail': 'Đã hủy yêu cầu đăng ký.'})
    response.delete_cookie(codes.COOKIE, path=codes.COOKIE_PATH)
    return response


@router.post('/register/verify', response_model=AuthSessionOut)
def verify_registration(payload: VerificationInput, request: Request, response: Response, db: Db):
    row, token, details = _pending_registration(request, db, True)
    codes.check_codes(db, row, token, payload.code)
    display_name = details.get('display_name')
    password_hash = details.get('password_hash')
    if not isinstance(display_name, str) or not display_name.strip() or not isinstance(password_hash, str) or not password_hash:
        row.consumed = True
        db.commit()
        raise HTTPException(status_code=400, detail='Dữ liệu đăng ký không hợp lệ. Hãy đăng ký lại.')
    if db.scalar(select(User.id).where(User.email == details['email'])):
        row.consumed = True
        db.commit()
        raise HTTPException(status_code=409, detail='Email này đã được sử dụng. Hãy đăng nhập hoặc dùng email khác.')
    try:
        user = User(
            email=details['email'],
            display_name=display_name,
            password_hash=password_hash,
            password_enabled=True,
            role='learner',
        )
        db.add(user)
        row.consumed = True
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail='Email này đã được sử dụng. Hãy đăng nhập hoặc dùng email khác.') from exc

    session, csrf_token = create_session(user.id, user.password_hash)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=os.environ.get('AUTH_COOKIE_SECURE', 'false').lower() == 'true',
        samesite='lax',
        path='/',
    )
    response.delete_cookie(codes.COOKIE, path=codes.COOKIE_PATH)
    return AuthSessionOut(user=user, csrf_token=csrf_token, expires_in=SESSION_TTL_SECONDS)


@router.post('/login', response_model=AuthSessionOut)
def login(credentials: LoginInput, request: Request, response: Response, db: Db):
    client_key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    attempts = [attempt for attempt in _login_attempts[client_key] if now - attempt < LOGIN_WINDOW_SECONDS]
    _login_attempts[client_key] = attempts
    if len(attempts) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(status_code=429, detail='Thử lại sau vài phút.')

    user = db.scalar(select(User).where(User.email == credentials.email.strip().lower()))
    if not user or not user.password_enabled or not verify_password(credentials.password, user.password_hash):
        attempts.append(now)
        _login_attempts[client_key] = attempts
        raise HTTPException(status_code=401, detail='Email hoặc mật khẩu không chính xác.')

    try:
        session, csrf_token = create_session(user.id, user.password_hash)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail='Xác thực chưa được cấu hình.') from exc
    _login_attempts.pop(client_key, None)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=os.environ.get('AUTH_COOKIE_SECURE', 'false').lower() == 'true',
        samesite='lax',
        path='/',
    )
    return AuthSessionOut(user=user, csrf_token=csrf_token, expires_in=SESSION_TTL_SECONDS)


@router.get('/me', response_model=AuthSessionOut)
def me(request: Request, response: Response, user: CurrentUser):
    response.headers['Cache-Control'] = 'private, no-store'
    claims = request.state.session_claims
    return AuthSessionOut(user=user, csrf_token=claims['csrf'], expires_in=max(0, claims['exp'] - int(time.time())))


@router.post('/activity')
def session_activity(request: Request, response: Response, user: CurrentUser) -> dict[str, int]:
    claims = request.state.session_claims
    csrf = request.headers.get('X-CSRF-Token', '')
    if not csrf or not hmac.compare_digest(csrf, claims['csrf']):
        raise HTTPException(status_code=403, detail='Yêu cầu xác thực CSRF không hợp lệ.')
    response.set_cookie(
        SESSION_COOKIE, renew_session(claims), max_age=SESSION_TTL_SECONDS,
        httponly=True, secure=os.environ.get('AUTH_COOKIE_SECURE', 'false').lower() == 'true',
        samesite='lax', path='/',
    )
    response.headers['Cache-Control'] = 'private, no-store'
    return {'expires_in': SESSION_TTL_SECONDS}


@router.get('/seasonal-appearance', response_model=SeasonalAppearanceOut)
def seasonal_appearance(response: Response, db: Db, _user: CurrentUser):
    response.headers['Cache-Control'] = 'private, no-store'
    settings = db.get(SeasonalAppearance, 1)
    return settings or SeasonalAppearanceOut(winter_enabled=False, revision=0)


@router.post('/logout', status_code=204)
def logout(request: Request, response: Response, user: CurrentUser):
    csrf_token = request.headers.get('X-CSRF-Token')
    if not csrf_token or csrf_token != request.state.session_claims['csrf']:
        raise HTTPException(status_code=403, detail='Yêu cầu xác thực CSRF không hợp lệ.')
    response.delete_cookie(SESSION_COOKIE, path='/')
