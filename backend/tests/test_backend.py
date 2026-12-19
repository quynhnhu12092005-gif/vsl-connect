import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_database_url, get_engine
from app.main import app
from app.models import Course, Lesson, Sign, User
from app.security import hash_password


@pytest.fixture
def client(tmp_path):
    old_url = os.environ.get('DATABASE_URL')
    old_auth_secret = os.environ.get('AUTH_TOKEN_SECRET')
    os.environ['DATABASE_URL'] = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    os.environ['AUTH_TOKEN_SECRET'] = 'test-authentication-secret-that-is-long-enough'
    get_engine.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'head')
    engine = get_engine()

    @event.listens_for(engine, 'connect')
    def enable_foreign_keys(connection, _record):
        connection.execute('PRAGMA foreign_keys=ON')

    with Session(engine) as session:
        session.add_all([
            User(id=1, email='admin@example.com', display_name='Admin', password_hash=hash_password('correct-horse-battery-staple'), role='admin'),
            User(id=2, email='learner@example.com', display_name='Learner', password_hash=hash_password('correct-horse-battery-staple'), role='learner'),
            Course(id=1, slug='public', title='Công khai', difficulty='Cơ bản', is_published=True),
            Course(id=2, slug='draft', title='Bản nháp', difficulty='Cơ bản', is_published=False),
            Lesson(id=1, course_id=1, title='Đã xuất bản', position=1, is_published=True),
            Lesson(id=2, course_id=1, title='Bản nháp', position=2, is_published=False),
            Sign(id=1, label='Xin chào', topic='Chào hỏi', region='Bắc', is_published=True),
            Sign(id=2, label='Xin lỗi', topic='Chào hỏi', region='Nam', is_published=True),
            Sign(id=3, label='Chưa duyệt', topic='Khác', region='Bắc', is_published=False),
        ])
        session.commit()
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()
    get_engine.cache_clear()
    if old_url is None:
        os.environ.pop('DATABASE_URL', None)
    else:
        os.environ['DATABASE_URL'] = old_url
    if old_auth_secret is None:
        os.environ.pop('AUTH_TOKEN_SECRET', None)
    else:
        os.environ['AUTH_TOKEN_SECRET'] = old_auth_secret


def test_shared_winter_appearance_requires_admin_to_change(client):
    read = '/api/v1/auth/seasonal-appearance'
    write = '/api/v1/admin/seasonal-appearance'
    assert client.get(read).status_code == 401
    assert client.put(write, json={'winter_enabled': True}).status_code == 401

    def login(email):
        response = client.post('/api/v1/auth/login', json={
            'email': email, 'password': 'correct-horse-battery-staple',
        })
        assert response.status_code == 200
        return {'X-CSRF-Token': response.json()['csrf_token']}

    admin = login('admin@example.com')
    assert client.get(read).json() == {'winter_enabled': False, 'revision': 0}
    assert client.put(write, json={'winter_enabled': True}).status_code == 403
    assert client.put(write, json={'winter_enabled': 'true'}, headers=admin).status_code == 422
    active = {'winter_enabled': True, 'revision': 1}
    assert client.put(write, json={'winter_enabled': True}, headers=admin).json() == active
    assert client.put(write, json={'winter_enabled': True}, headers=admin).json() == active
    logs = client.get('/api/v1/admin/audit-logs').json()
    assert len(logs) == 1 and logs[0]['resource_type'] == 'seasonal_appearance'

    learner = login('learner@example.com')
    response = client.get(read)
    assert response.json() == active
    assert response.headers['cache-control'] == 'private, no-store'
    assert client.put(write, json={'winter_enabled': False}, headers=learner).status_code == 403

    admin = login('admin@example.com')
    assert client.put(write, json={'winter_enabled': False}, headers=admin).json() == {
        'winter_enabled': False, 'revision': 2,
    }
    assert client.put(write, json={'winter_enabled': True}, headers=admin).json() == {
        'winter_enabled': True, 'revision': 3,
    }


def test_drop_sign_source_keeps_existing_dictionary_entry(tmp_path, monkeypatch):
    database_url = f"sqlite:///{(tmp_path / 'sign-source.db').as_posix()}"
    monkeypatch.setenv('DATABASE_URL', database_url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'h26a_seasonal_appearance')
    engine = create_engine(database_url)
    try:
        video_url = 'https://res.cloudinary.com/test-cloud/video/upload/sign.mp4'
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO signs (id, label, topic, region, description, video_url, source, is_published) "
                "VALUES (1, 'Xin chào', 'Chào hỏi', 'Bắc', 'Mô tả', :video_url, 'Ghi chú cũ', true)"
            ), {'video_url': video_url})

        command.upgrade(config, 'j26b_drop_sign_source')
        assert 'source' not in {column['name'] for column in inspect(engine).get_columns('signs')}
        with Session(engine) as session:
            sign = session.get(Sign, 1)
            assert (sign.label, sign.topic, sign.region, sign.description, sign.video_url, sign.is_published) == (
                'Xin chào', 'Chào hỏi', 'Bắc', 'Mô tả', video_url, True,
            )

        command.downgrade(config, 'h26a_seasonal_appearance')
        with engine.connect() as connection:
            assert connection.execute(text('SELECT source, video_url FROM signs WHERE id = 1')).one() == (None, video_url)
    finally:
        engine.dispose()


def test_public_content_and_pagination(client):
    assert client.get('/health').json() == {'status': 'ok'}
    assert client.get('/health/ready').status_code == 200
    assert [item['slug'] for item in client.get('/api/v1/courses').json()] == ['public']
    assert [item['slug'] for item in client.get('/api/v1/courses', params={'q': 'khai', 'difficulty': 'Cơ bản', 'limit': 1}).json()] == ['public']
    assert client.get('/api/v1/courses', params={'q': 'nháp'}).json() == []
    assert client.get('/api/v1/courses', params={'q': 'khai', 'difficulty': 'Nâng cao'}).json() == []
    assert client.get('/api/v1/courses/draft').status_code == 404
    assert client.get('/api/v1/courses/draft/lessons').status_code == 404
    assert [item['id'] for item in client.get('/api/v1/courses/public/lessons').json()] == [1]
    assert [item['id'] for item in client.get('/api/v1/signs', params={'region': 'Bắc'}).json()] == [1]
    assert [item['id'] for item in client.get('/api/v1/signs', params={'q': 'lỗi'}).json()] == [2]
    assert [item['id'] for item in client.get('/api/v1/signs', params={'q': 'Chào hỏi', 'limit': 1, 'offset': 1}).json()] == [2]
    assert [item['id'] for item in client.get('/api/v1/signs', params={'q': 'Bắc'}).json()] == [1]
    assert client.get('/api/v1/signs/topics').json() == ['Chào hỏi']
    assert [item['id'] for item in client.get('/api/v1/signs', params={'topic': 'Chào hỏi', 'q': 'lỗi', 'limit': 6}).json()] == [2]
    assert client.get('/api/v1/signs', params={'topic': 'Khác'}).json() == []
    assert client.get('/api/v1/signs/3').status_code == 404
    assert len(client.get('/api/v1/signs', params={'limit': 1, 'offset': 1}).json()) == 1
    assert client.get('/api/v1/signs', params={'limit': 101}).status_code == 422
    assert client.get('/api/v1/signs', params={'offset': -1}).status_code == 422


def test_database_constraints(client):
    engine = get_engine()
    with Session(engine) as session:
        session.add(Lesson(course_id=1, title='Trùng thứ tự', position=1, is_published=False))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(Lesson(course_id=999, title='Không có khóa học', position=1, is_published=False))
        with pytest.raises(IntegrityError):
            session.commit()


def test_unconfigured_database(monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    for name in ('MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_DATABASE', 'MYSQL_HOST'):
        monkeypatch.delenv(name, raising=False)
    get_engine.cache_clear()
    with TestClient(app) as client:
        assert client.get('/health').status_code == 200
        assert client.get('/health/ready').status_code == 503
        assert client.get('/api/v1/courses').status_code == 503


def test_database_url_supports_special_characters(monkeypatch):
    monkeypatch.delenv('DATABASE_URL', raising=False)
    monkeypatch.setenv('MYSQL_USER', 'vsl')
    monkeypatch.setenv('MYSQL_PASSWORD', 'a@b:c/%')
    monkeypatch.setenv('MYSQL_DATABASE', 'vsl_connect')
    monkeypatch.setenv('MYSQL_HOST', 'db')
    url = get_database_url()
    assert url.password == 'a@b:c/%'
    assert url.host == 'db'


def test_admin_crud_requires_admin_session_and_csrf(client):
    assert client.get('/api/v1/admin/overview').status_code == 401

    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    assert login.status_code == 200
    csrf_headers = {'X-CSRF-Token': login.json()['csrf_token']}
    assert client.get('/api/v1/admin/overview').json() == {'courses': 2, 'lessons': 2, 'signs': 3, 'users': 2}

    course_payload = {'slug': 'admin-course', 'title': 'Admin course', 'description': '', 'difficulty': 'Basic', 'is_published': False}
    assert client.post('/api/v1/admin/courses', json=course_payload).status_code == 403
    course = client.post('/api/v1/admin/courses', json=course_payload, headers=csrf_headers)
    assert course.status_code == 201
    course_id = course.json()['id']

    lesson = client.post('/api/v1/admin/lessons', json={'course_id': course_id, 'title': 'First lesson', 'description': '', 'position': 1, 'video_url': None, 'captions_url': None, 'is_published': False}, headers=csrf_headers)
    assert lesson.status_code == 201
    sign_payload = {'label': 'Test sign', 'topic': 'Test', 'region': 'North', 'description': '', 'video_url': None, 'is_published': False}
    sign = client.post('/api/v1/admin/signs', json=sign_payload, headers=csrf_headers)
    assert sign.status_code == 201
    updated_sign = client.put(f"/api/v1/admin/signs/{sign.json()['id']}", json={
        **sign_payload, 'is_published': True,
    }, headers=csrf_headers)
    assert updated_sign.status_code == 200
    assert updated_sign.json()['is_published'] is True
    assert 'source' not in updated_sign.json()
    user = client.post('/api/v1/admin/users', json={'email': 'new@example.com', 'display_name': 'New user', 'password': 'another-correct-password', 'role': 'learner'}, headers=csrf_headers)
    assert user.status_code == 201
    updated_user = client.put(f"/api/v1/admin/users/{user.json()['id']}", json={'display_name': 'Updated user', 'password': None, 'role': 'learner'}, headers=csrf_headers)
    assert updated_user.json()['display_name'] == 'Updated user'

    assert client.delete(f"/api/v1/admin/courses/{course_id}", headers=csrf_headers).status_code == 409
    assert client.delete(f"/api/v1/admin/lessons/{lesson.json()['id']}", headers=csrf_headers).status_code == 204
    assert client.delete(f"/api/v1/admin/courses/{course_id}", headers=csrf_headers).status_code == 204
    assert client.delete(f"/api/v1/admin/signs/{sign.json()['id']}", headers=csrf_headers).status_code == 204
    assert client.delete(f"/api/v1/admin/users/{user.json()['id']}", headers=csrf_headers).status_code == 204
    assert client.post('/api/v1/auth/logout').status_code == 403
    assert client.post('/api/v1/auth/logout', headers=csrf_headers).status_code == 204
    assert client.get('/api/v1/admin/overview').status_code == 401


def test_guest_learning_and_account_owned_saves(client):
    progress = '/api/v1/learning/progress'
    completion = '/api/v1/learning/lessons/1/completion'
    results = '/api/v1/learning/review-results'
    round_url = results + '/ed548807-9b7d-47e6-a8a4-2143f5b198fd'
    payload = {'mode': 'match', 'score': 200, 'correct': 2, 'mistakes': 0, 'seconds': 20}

    assert client.get('/api/v1/signs').status_code == 200
    assert client.get('/api/v1/courses/public/lessons').status_code == 200
    assert client.get('/api/v1/rooms').status_code == 401
    assert client.get(progress).status_code == 401
    assert client.get(results).status_code == 401
    assert client.put(completion).status_code == 401
    assert client.put(round_url, json=payload).status_code == 401

    login = client.post('/api/v1/auth/login', json={'email': 'learner@example.com', 'password': 'correct-horse-battery-staple'})
    csrf = {'X-CSRF-Token': login.json()['csrf_token']}
    assert client.put(completion).status_code == 403
    assert client.put(round_url, json=payload).status_code == 403
    assert client.put('/api/v1/learning/lessons/2/completion', headers=csrf).status_code == 404
    assert client.put(completion, headers=csrf).status_code == 204
    assert client.put(completion, headers=csrf).status_code == 204
    assert client.get(progress).json() == {'completed_lesson_ids': [1], 'total_lessons': 1}
    assert client.put(round_url, headers=csrf, json={**payload, 'score': -1}).status_code == 422
    assert client.put(round_url, headers=csrf, json=payload).status_code == 204
    assert client.put(round_url, headers=csrf, json={**payload, 'score': 900}).status_code == 204
    assert client.get(results).json() == [payload]

    client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    assert client.get(progress).json()['completed_lesson_ids'] == []
    assert client.get(results).json() == []


def test_learner_cannot_access_admin_api(client):
    login = client.post('/api/v1/auth/login', json={'email': 'learner@example.com', 'password': 'correct-horse-battery-staple'})
    assert login.status_code == 200
    assert client.get('/api/v1/admin/users').status_code == 403


def test_admin_audit_logs_record_content_changes(client):
    assert client.get('/api/v1/admin/audit-logs').status_code == 401
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    csrf_headers = {'X-CSRF-Token': login.json()['csrf_token']}
    payload = {'slug': 'audit-course', 'title': 'Audit course', 'description': '', 'difficulty': 'Basic', 'is_published': False}
    created = client.post('/api/v1/admin/courses', json=payload, headers=csrf_headers)
    assert created.status_code == 201
    course_id = created.json()['id']
    updated = client.put(f'/api/v1/admin/courses/{course_id}', json={**payload, 'title': 'Updated audit course'}, headers=csrf_headers)
    assert updated.status_code == 200
    assert client.delete(f'/api/v1/admin/courses/{course_id}', headers=csrf_headers).status_code == 204

    logs = client.get('/api/v1/admin/audit-logs').json()
    assert [(item['action'], item['resource_type'], item['resource_label']) for item in logs] == [
        ('deleted', 'course', 'Updated audit course'),
        ('updated', 'course', 'Updated audit course'),
        ('created', 'course', 'Audit course'),
    ]
    assert all(item['actor_name'] == 'Admin' for item in logs)
    assert 'password' not in str(logs).lower()


def test_registration_requires_email_verification_before_creating_account(client, monkeypatch):
    payload = {'email': ' New@Example.com ', 'display_name': '  New learner  ', 'password': 'a-strong-password'}
    from collections import defaultdict
    monkeypatch.setattr('app.auth._registration_attempts', defaultdict(list))
    mailbox = []
    monkeypatch.setattr('app.verification.send_verification_email', lambda email, code: mailbox.append((email, code)))
    response = client.post('/api/v1/auth/register', json=payload)
    assert response.status_code == 202
    assert client.get('/api/v1/auth/me').status_code == 401
    with Session(get_engine()) as session:
        from sqlalchemy import select
        user = session.scalar(select(User).where(User.email == 'new@example.com'))
        assert user is None
    pending = client.get('/api/v1/auth/register/pending')
    assert pending.status_code == 200
    assert pending.json()['email'] == 'n***@example.com'
    assert client.post('/api/v1/auth/register/verify', json={'code': mailbox[-1][1]}).status_code == 403
    verified = client.post(
        '/api/v1/auth/register/verify',
        json={'code': mailbox[-1][1]},
        headers={'X-CSRF-Token': pending.json()['csrf_token']},
    )
    assert verified.status_code == 200
    assert any(cookie.startswith('vsl_session=') and 'Max-Age=1800' in cookie for cookie in verified.headers.get_list('set-cookie'))
    assert verified.json()['user']['role'] == 'learner'
    with Session(get_engine()) as session:
        user = session.scalar(select(User).where(User.email == 'new@example.com'))
        assert user.display_name == 'New learner'
        assert user.password_hash != payload['password']
    assert client.get('/api/v1/auth/me').status_code == 200
    duplicate = client.post('/api/v1/auth/register', json={**payload, 'password': 'different-password'})
    assert duplicate.status_code == 409


def test_registration_validation_and_rate_limit(client, monkeypatch):
    from collections import defaultdict
    monkeypatch.setattr('app.auth._registration_attempts', defaultdict(list))
    monkeypatch.setattr('app.verification.send_verification_email', lambda _email, _code: None)
    payload = {'email': 'new@example.com', 'display_name': 'Learner', 'password': 'a-strong-password'}
    for invalid in ({'email': 'bad-email'}, {'display_name': '   '}, {'password': 'short'}, {'role': 'admin'}):
        assert client.post('/api/v1/auth/register', json={**payload, **invalid}).status_code == 422
    for _ in range(5):
        assert client.post('/api/v1/auth/register', json=payload).status_code == 202
    assert client.post('/api/v1/auth/register', json=payload).status_code == 429


def test_password_change_invalidates_existing_session(client):
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    csrf_headers = {'X-CSRF-Token': login.json()['csrf_token']}
    result = client.put('/api/v1/admin/users/1', json={'display_name': 'Admin', 'password': 'a-new-strong-password', 'role': 'admin'}, headers=csrf_headers)
    assert result.status_code == 200
    assert client.get('/api/v1/admin/overview').status_code == 401
    assert client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'a-new-strong-password'}).status_code == 200


@pytest.fixture
def google_config(monkeypatch):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'test-client-id')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'test-client-secret')
    monkeypatch.setenv('GOOGLE_REDIRECT_URI', 'http://localhost:8080/api/v1/auth/google/callback')
    monkeypatch.setenv('GOOGLE_ADMIN_REDIRECT_URI', 'http://127.0.0.1:8080/api/v1/auth/google/callback')
    mailbox = []
    monkeypatch.setattr('app.google_auth.mail_configured', lambda: True)
    monkeypatch.setattr('app.profile.mail_configured', lambda: True)
    monkeypatch.setattr('app.verification.send_verification_email', lambda email, code: mailbox.append((email, code)))
    return mailbox


def confirm_google(client, mailbox):
    pending = client.get('/api/v1/auth/google/pending').json()
    body = {'code': mailbox[-2][1], 'google_code': mailbox[-1][1]} if pending['google_email'] else {'code': mailbox[-1][1]}
    return client.post('/api/v1/auth/google/verify', json=body, headers={'X-CSRF-Token': pending['csrf_token']})


def start_google(client, path='/api/v1/auth/google/start', headers=None):
    response = client.post(path, headers=headers) if headers else client.get(path)
    assert response.status_code == 200
    params = parse_qs(urlparse(response.json()['url']).query)
    assert params['code_challenge_method'] == ['S256']
    return params['state'][0]


def test_google_new_user_and_state_validation(client, google_config, monkeypatch):
    monkeypatch.setattr('app.google_auth.verify_google_code', lambda code, verifier, nonce, admin_origin: {'sub': 'google-new', 'email': 'new-google@example.com', 'name': 'Google User'})
    older_state = start_google(client)
    state = start_google(client)
    invalid = client.get('/api/v1/auth/google/callback', params={'state': older_state, 'code': 'old-code'}, follow_redirects=False)
    assert invalid.status_code == 303 and 'google_error=invalid' in invalid.headers['location']
    assert not google_config
    assert client.get('/api/v1/auth/me').status_code == 401
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/dang-nhap?google_pending=1'
    assert client.get('/api/v1/auth/me').status_code == 401
    verified = confirm_google(client, google_config)
    assert verified.status_code == 200
    assert any(cookie.startswith('vsl_session=') and 'Max-Age=1800' in cookie for cookie in verified.headers.get_list('set-cookie'))
    assert client.get('/api/v1/auth/me').json()['user']['role'] == 'learner'
    replay = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert 'google_error=invalid' in replay.headers['location']
    assert len(google_config) == 1
    assert client.get('/api/v1/auth/me').status_code == 200
    assert client.get('/api/v1/admin/overview').status_code == 403
    csrf = client.get('/api/v1/auth/me').json()['csrf_token']
    assert client.post('/api/v1/auth/logout', headers={'X-CSRF-Token': csrf}).status_code == 204
    monkeypatch.setattr('app.google_auth.mail_configured', lambda: False)
    state = start_google(client)
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'returning-code'}, follow_redirects=False)
    assert response.headers['location'] == '/dang-nhap?google_success=1'
    assert any(cookie.startswith('vsl_session=') and 'Max-Age=1800' in cookie for cookie in response.headers.get_list('set-cookie'))
    assert len(google_config) == 1
    assert client.get('/api/v1/auth/me').json()['user']['email'] == 'new-google@example.com'

    started = client.get('/api/v1/auth/google/start', headers={'X-VSL-Tab-Login': '1'})
    tab_state = parse_qs(urlparse(started.json()['url']).query)['state'][0]
    response = client.get('/api/v1/auth/google/callback',
                          params={'state': tab_state, 'code': 'linked-code'}, follow_redirects=False)
    destination = urlparse(response.headers['location'])
    assert destination.path == '/dang-nhap'
    assert parse_qs(destination.query) == {'google_success': ['1']}
    assert parse_qs(destination.fragment) == {'vsl_google_return': [tab_state]}


def test_google_existing_email_requires_explicit_link(client, google_config, monkeypatch):
    monkeypatch.setattr('app.google_auth.verify_google_code', lambda code, verifier, nonce, admin_origin: {'sub': 'google-admin', 'email': 'admin@example.com', 'name': 'Admin'})
    state = start_google(client, '/api/v1/auth/google/start?return_to=admin')
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert 'google_pending=1' in response.headers['location']
    assert client.get('/api/v1/auth/me').status_code == 401
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    assert login.json()['user']['is_google_linked'] is False
    csrf = {'X-CSRF-Token': login.json()['csrf_token']}
    assert client.post('/api/v1/auth/google/link').status_code == 403
    state = start_google(client, '/api/v1/auth/google/link', csrf)
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/tai-khoan?google_pending=1'
    assert client.get('/api/v1/auth/me').json()['user']['is_google_linked'] is False
    assert confirm_google(client, google_config).status_code == 200
    assert client.get('/api/v1/auth/me').json()['user']['is_google_linked'] is True
    assert client.post('/api/v1/auth/logout', headers={'X-CSRF-Token': client.get('/api/v1/auth/me').json()['csrf_token']}).status_code == 204
    sent_count = len(google_config)
    state = start_google(client, '/api/v1/auth/google/start?return_to=admin')
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/admin?google_success=1'
    assert len(google_config) == sent_count
    assert client.get('/api/v1/admin/overview').status_code == 200


def test_google_unlink(client, google_config):
    with Session(get_engine()) as session:
        session.get(User, 1).google_sub = 'google-admin'
        session.commit()
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    csrf = {'X-CSRF-Token': login.json()['csrf_token']}
    assert login.json()['user']['is_google_linked'] is True
    assert client.post('/api/v1/auth/google/unlink').status_code == 403
    assert client.post('/api/v1/auth/google/unlink', headers=csrf).status_code == 400
    assert google_config == []
    res = client.post('/api/v1/auth/google/unlink', headers=csrf, json={'current_password': 'correct-horse-battery-staple'})
    assert res.status_code == 200
    assert client.get('/api/v1/auth/me').json()['user']['is_google_linked'] is True
    confirmed = confirm_google(client, google_config)
    assert confirmed.status_code == 200
    csrf = {'X-CSRF-Token': confirmed.json()['csrf_token']}
    assert client.get('/api/v1/auth/me').json()['user']['is_google_linked'] is False
    assert client.post('/api/v1/auth/google/unlink', headers=csrf).status_code == 400


def test_google_link_rejects_different_email_and_missing_session(client, google_config, monkeypatch):
    monkeypatch.setattr('app.google_auth.verify_google_code', lambda code, verifier, nonce, admin_origin: {'sub': 'other-google', 'email': 'other@example.com', 'name': 'Other'})
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    csrf = {'X-CSRF-Token': login.json()['csrf_token']}
    state = start_google(client, '/api/v1/auth/google/link', csrf)
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert 'google_pending=1' in response.headers['location']
    assert len(google_config) == 2
    assert client.get('/api/v1/auth/me').json()['user']['is_google_linked'] is False
    state = start_google(client, '/api/v1/auth/google/link', csrf)
    assert client.post('/api/v1/auth/logout', headers=csrf).status_code == 204
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert 'google_error=session_expired' in response.headers['location']
    with Session(get_engine()) as session:
        assert session.get(User, 1).google_sub is None


def test_google_admin_host_uses_its_own_callback_and_session(client, google_config, monkeypatch):
    with Session(get_engine()) as session:
        session.get(User, 1).google_sub = 'google-admin'
        session.commit()

    calls = []
    def verify(code, verifier, nonce, admin_origin):
        calls.append(admin_origin)
        return {'sub': 'google-admin', 'email': 'admin@example.com', 'name': 'Admin'}
    monkeypatch.setattr('app.google_auth.verify_google_code', verify)

    with TestClient(app, base_url='http://127.0.0.1:8080') as admin_client:
        assert admin_client.get('/api/v1/auth/google/status').json()['configured'] is True
        response = admin_client.get('/api/v1/auth/google/start?return_to=admin')
        params = parse_qs(urlparse(response.json()['url']).query)
        assert params['redirect_uri'] == ['http://127.0.0.1:8080/api/v1/auth/google/callback']
        callback = admin_client.get('/api/v1/auth/google/callback', params={'state': params['state'][0], 'code': 'test-code'}, follow_redirects=False)
        assert callback.headers['location'] == '/?google_success=1'
        assert not google_config
        assert calls == [True]
        assert admin_client.get('/api/v1/admin/overview').status_code == 200
        assert client.get('/api/v1/auth/me').status_code == 401


@pytest.mark.parametrize('purpose,destination', [('login', '/dang-nhap'), ('admin', '/admin')])
def test_google_shared_domain_preserves_destination_and_requires_otp(
    client, google_config, monkeypatch, purpose, destination,
):
    callback_uri = 'https://vsl-connect.vercel.app/api/v1/auth/google/callback'
    monkeypatch.setenv('GOOGLE_REDIRECT_URI', callback_uri)
    monkeypatch.setenv('GOOGLE_ADMIN_REDIRECT_URI', callback_uri)
    monkeypatch.setenv('AUTH_COOKIE_SECURE', 'true')
    calls = []

    def verify(code, verifier, nonce, admin_origin):
        calls.append(admin_origin)
        return {'sub': 'shared-host-user', 'email': 'shared@example.com', 'name': 'Shared User'}

    monkeypatch.setattr('app.google_auth.verify_google_code', verify)
    with TestClient(app, base_url='https://vsl-connect.vercel.app') as cloud_client:
        start = cloud_client.get('/api/v1/auth/google/start', params={'return_to': purpose})
        assert start.status_code == 200
        params = parse_qs(urlparse(start.json()['url']).query)
        assert params['redirect_uri'] == [callback_uri]
        response = cloud_client.get('/api/v1/auth/google/callback',
            params={'state': params['state'][0], 'code': 'test-code'}, follow_redirects=False)
        assert response.headers['location'] == destination + '?google_pending=1'
        assert cloud_client.get('/api/v1/auth/me').status_code == 401
        assert len(google_config) > 0
        assert confirm_google(cloud_client, google_config).status_code == 200
        assert calls == [False]
        # Selecting the admin destination must never grant administrator rights.
        assert cloud_client.get('/api/v1/auth/me').json()['user']['role'] == 'learner'
        assert cloud_client.get('/api/v1/admin/overview').status_code == 403


def test_media_upload_requires_admin_csrf_and_configuration(client, monkeypatch):
    image = b'\x89PNG\r\n\x1a\nexample'
    headers = {'Content-Type': 'image/png'}
    assert client.post('/api/v1/admin/media/upload', content=image, headers=headers).status_code == 401
    login = client.post('/api/v1/auth/login', json={'email': 'learner@example.com', 'password': 'correct-horse-battery-staple'})
    assert client.post('/api/v1/admin/media/upload', content=image, headers={**headers, 'X-CSRF-Token': login.json()['csrf_token']}).status_code == 403
    client.post('/api/v1/auth/logout', headers={'X-CSRF-Token': login.json()['csrf_token']})
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    assert client.post('/api/v1/admin/media/upload', content=image, headers=headers).status_code == 403
    monkeypatch.delenv('CLOUDINARY_CLOUD_NAME', raising=False)
    headers['X-CSRF-Token'] = login.json()['csrf_token']
    assert client.post('/api/v1/admin/media/upload', content=image, headers=headers).status_code == 503


def test_media_upload_validates_files_and_forwards_to_cloudinary(client, monkeypatch):
    import hashlib
    import app.media as media
    monkeypatch.setenv('CLOUDINARY_FOLDER', 'vsl-connect')
    monkeypatch.setenv('CLOUDINARY_CLOUD_NAME', 'test-cloud')
    monkeypatch.setenv('CLOUDINARY_API_KEY', 'test-key')
    monkeypatch.setenv('CLOUDINARY_API_SECRET', 'test-secret')
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    headers = {'Content-Type': 'image/png', 'X-CSRF-Token': login.json()['csrf_token']}
    assert client.post('/api/v1/admin/media/upload', content=b'<script>', headers=headers).status_code == 415
    assert client.post('/api/v1/admin/media/upload', content=b'', headers=headers).status_code == 400
    assert client.post('/api/v1/admin/media/upload', content=b'hello', headers={**headers, 'Content-Type': 'text/html'}).status_code == 415
    monkeypatch.setitem(media.FORMATS, 'image/png', ('image', 'png', 20))
    assert client.post('/api/v1/admin/media/upload', content=b'\x89PNG\r\n\x1a\n' + b'a' * 13, headers=headers).status_code == 413

    class CloudinaryResponse:
        status_code = 200
        def json(self):
            return {'secure_url': 'https://res.cloudinary.com/test-cloud/image/upload/sample.png', 'public_id': 'vsl-connect/sample', 'resource_type': 'image'}

    def cloudinary_post(url, data, files, timeout):
        assert url == 'https://api.cloudinary.com/v1_1/test-cloud/image/upload'
        assert data['signature'] == hashlib.sha1(f"folder=vsl-connect&timestamp={data['timestamp']}test-secret".encode()).hexdigest()
        assert files['file'][1].read() == b'\x89PNG\r\n\x1a\nexample'
        return CloudinaryResponse()

    monkeypatch.setattr(media.requests, 'post', cloudinary_post)
    result = client.post('/api/v1/admin/media/upload', content=b'\x89PNG\r\n\x1a\nexample', headers=headers)
    assert result.status_code == 201
    assert result.json()['public_id'] == 'vsl-connect/sample'
    assert 'test-secret' not in result.text


def test_media_upload_video_and_cloudinary_failure(client, monkeypatch):
    import app.media as media
    monkeypatch.setenv('CLOUDINARY_CLOUD_NAME', 'test-cloud')
    monkeypatch.setenv('CLOUDINARY_API_KEY', 'test-key')
    monkeypatch.setenv('CLOUDINARY_API_SECRET', 'test-secret')
    login = client.post('/api/v1/auth/login', json={'email': 'admin@example.com', 'password': 'correct-horse-battery-staple'})
    headers = {'Content-Type': 'video/mp4', 'X-CSRF-Token': login.json()['csrf_token']}
    video = b'\x00\x00\x00\x18ftypmp42video'

    class CloudinaryResponse:
        status_code = 200
        def json(self):
            return {'secure_url': 'https://res.cloudinary.com/test-cloud/video/upload/sample.mp4', 'public_id': 'vsl-connect/sample', 'resource_type': 'video'}

    def cloudinary_post(url, data, files, timeout):
        assert url.endswith('/video/upload')
        assert files['file'][1].read() == video
        return CloudinaryResponse()

    monkeypatch.setattr(media.requests, 'post', cloudinary_post)
    result = client.post('/api/v1/admin/media/upload', content=video, headers=headers)
    assert result.status_code == 201
    assert result.json()['resource_type'] == 'video'
    def fail(*args, **kwargs):
        raise media.requests.Timeout('sensitive upstream details')
    monkeypatch.setattr(media.requests, 'post', fail)
    response = client.post('/api/v1/admin/media/upload', content=video, headers=headers)
    assert response.status_code == 502
    assert 'sensitive upstream details' not in response.text

    rejected = media.requests.Response()
    rejected.status_code = 401
    rejected._content = b'{"error":{"message":"sensitive upstream details"}}'
    monkeypatch.setattr(media.requests, 'post', lambda *args, **kwargs: rejected)
    response = client.post('/api/v1/admin/media/upload', content=video, headers=headers)
    assert response.status_code == 502
    assert 'HTTP 401' in response.json()['detail']
    assert 'sensitive upstream details' not in response.text

    rejected.status_code = 200
    rejected._content = b'[]'
    response = client.post('/api/v1/admin/media/upload', content=video, headers=headers)
    assert response.status_code == 502


def test_google_id_token_nonce_and_email_verification(monkeypatch):
    from app.google_auth import verify_google_code
    class TokenResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {'id_token': 'test-token'}
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'test-client-id')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'test-secret')
    monkeypatch.setenv('GOOGLE_REDIRECT_URI', 'http://localhost:8080/api/v1/auth/google/callback')
    monkeypatch.setattr('app.google_auth.requests.post', lambda *args, **kwargs: TokenResponse())
    monkeypatch.setattr('app.google_auth.id_token.verify_oauth2_token', lambda *args: {'nonce': 'expected', 'email_verified': False, 'sub': 'id', 'email': 'email@example.com'})
    with pytest.raises(ValueError):
        verify_google_code('code', 'verifier', 'expected')
    monkeypatch.setattr('app.google_auth.id_token.verify_oauth2_token', lambda *args: {'nonce': 'wrong', 'email_verified': True, 'sub': 'id', 'email': 'email@example.com'})
    with pytest.raises(ValueError):
        verify_google_code('code', 'verifier', 'expected')

# Avatar uploads are exercised against the fixture's disposable SQLite database.
def avatar_fixture_bytes(format='PNG', size=(400, 250)):
    from io import BytesIO
    from PIL import Image
    output = BytesIO()
    image = Image.new('RGB', size, (45, 130, 110))
    exif = Image.Exif()
    exif[0x010F] = 'Private camera metadata'
    image.save(output, format=format, exif=exif)
    return output.getvalue()


def avatar_login(client):
    response = client.post('/api/v1/auth/login', json={'email': 'learner@example.com', 'password': 'correct-horse-battery-staple'})
    assert response.status_code == 200
    return {'X-CSRF-Token': response.json()['csrf_token']}


def test_avatar_requires_session_csrf_and_owner_access(client):
    data = avatar_fixture_bytes()
    assert client.put('/api/v1/profile/avatar', content=data, headers={'Content-Type': 'image/png'}).status_code == 401
    assert client.get('/api/v1/profile/avatar/2').status_code == 401
    headers = avatar_login(client)
    assert client.put('/api/v1/profile/avatar', content=data, headers={'Content-Type': 'image/png'}).status_code == 403
    assert client.delete('/api/v1/profile/avatar').status_code == 403
    assert client.get('/api/v1/profile/avatar/1').status_code == 403
    assert client.get('/api/v1/profile/avatar/2').status_code == 404
    assert client.get('/api/v1/auth/me').json()['user']['avatar_url'] is None


def test_avatar_is_normalized_persistent_and_replaceable(client):
    from io import BytesIO
    from PIL import Image
    headers = avatar_login(client)
    uploaded = client.put('/api/v1/profile/avatar', content=avatar_fixture_bytes('JPEG'), headers={**headers, 'Content-Type': 'image/jpeg'})
    assert uploaded.status_code == 200
    user = uploaded.json()
    assert user['id'] == 2 and user['role'] == 'learner'
    assert user['avatar_url'].startswith('/api/v1/profile/avatar/2?v=')
    assert 'avatar_image' not in user and 'password_hash' not in user
    image_response = client.get(user['avatar_url'])
    assert image_response.status_code == 200
    assert image_response.headers['content-type'] == 'image/webp'
    assert image_response.headers['cache-control'] == 'no-store'
    assert image_response.headers['x-content-type-options'] == 'nosniff'
    assert len(image_response.content) <= 60 * 1024
    with Image.open(BytesIO(image_response.content)) as image:
        assert image.size == (256, 256)
        assert image.format == 'WEBP'
        assert not image.getexif()
    assert client.get('/api/v1/auth/me').json()['user']['avatar_url'] == user['avatar_url']
    # A fresh session sees the same saved thumbnail.
    headers = avatar_login(client)
    assert client.get('/api/v1/auth/me').json()['user']['avatar_url'] == user['avatar_url']
    replaced = client.put('/api/v1/profile/avatar', content=avatar_fixture_bytes(), headers={**headers, 'Content-Type': 'image/png'})
    assert replaced.status_code == 200
    assert replaced.json()['avatar_url'] != user['avatar_url']
    removed = client.delete('/api/v1/profile/avatar', headers=headers)
    assert removed.status_code == 200 and removed.json()['avatar_url'] is None
    assert client.get('/api/v1/profile/avatar/2').status_code == 404
    with Session(get_engine()) as db:
        assert db.get(User, 2).avatar_image is None
        assert db.get(User, 1).avatar_version is None


def test_avatar_rejects_invalid_formats_size_and_pixels(client, monkeypatch):
    import app.profile as profile
    headers = avatar_login(client)
    assert client.put('/api/v1/profile/avatar', content=b'', headers={**headers, 'Content-Type': 'image/png'}).status_code == 400
    assert client.put('/api/v1/profile/avatar', content=b'<svg/>', headers={**headers, 'Content-Type': 'image/svg+xml'}).status_code == 415
    assert client.put('/api/v1/profile/avatar', content=b'not an image', headers={**headers, 'Content-Type': 'image/png'}).status_code == 422
    assert client.put('/api/v1/profile/avatar', content=avatar_fixture_bytes(), headers={**headers, 'Content-Type': 'image/jpeg'}).status_code == 415
    assert client.put('/api/v1/profile/avatar', content=b'0' * (profile.MAX_UPLOAD_BYTES + 1), headers={**headers, 'Content-Type': 'image/png'}).status_code == 413
    assert client.put('/api/v1/profile/avatar', content=avatar_fixture_bytes(size=(16, 16)), headers={**headers, 'Content-Type': 'image/png'}).status_code == 422
    monkeypatch.setattr(profile, 'MAX_AVATAR_PIXELS', 1000)
    assert client.put('/api/v1/profile/avatar', content=avatar_fixture_bytes(), headers={**headers, 'Content-Type': 'image/png'}).status_code == 422
    assert client.get('/api/v1/auth/me').json()['user']['avatar_url'] is None
