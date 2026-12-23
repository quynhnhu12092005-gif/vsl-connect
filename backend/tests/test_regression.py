"""Additional regression checks using the migrated SQLite test fixture."""
from uuid import uuid4
from types import SimpleNamespace
import time

import pytest
from fastapi.testclient import TestClient

from app import gesture
from app import security
from app.main import app
from app.auth import SESSION_COOKIE
from test_backend import client
from test_rooms import sign_in, PASSWORD

ROOT = '/api/v1'
LEARNER = 'learner@example.com'
RESULTS = ROOT + '/learning/review-results'
ROUND = dict(mode='blast', correct=1, mistakes=0, score=100, seconds=3)


def test_session_cookie_and_logout(client, monkeypatch):
    monkeypatch.setenv('AUTH_COOKIE_SECURE', 'true')
    with TestClient(app, base_url='https://testserver') as browser:
        login = browser.post(ROOT + '/auth/login', json={'email': LEARNER, 'password': PASSWORD})
        assert login.status_code == 200
        assert 'Max-Age=1800' in login.headers['set-cookie']
        cookie = next(c for c in browser.cookies.jar if c.name == SESSION_COOKIE)
        assert cookie.secure and cookie.has_nonstandard_attr('HttpOnly')
        assert cookie.get_nonstandard_attr('SameSite').lower() == 'lax'
        assert 'password_hash' not in login.json()['user']
        current = browser.get(ROOT + '/auth/me')
        assert current.status_code == 200
        assert {'private', 'no-store'} <= set(current.headers['cache-control'].split(', '))
        assert browser.post(ROOT + '/auth/logout', headers={
            'X-CSRF-Token': login.json()['csrf_token']
        }).status_code == 204
        signed_out = browser.get(ROOT + '/auth/me')
        assert signed_out.status_code == 401
        assert {'private', 'no-store'} <= set(signed_out.headers['cache-control'].split(', '))


def test_session_expires_at_thirty_minutes(client, monkeypatch):
    # Freeze the clock in the token helper without changing the system clock.
    clock = SimpleNamespace(time=lambda: 10_000)
    monkeypatch.setattr(security, 'time', clock)
    token, _ = security.create_session(1, 'password-hash')
    assert security.read_session(token)['exp'] == 11_800
    clock.time = lambda: 11_799
    assert security.read_session(token) is not None
    clock.time = lambda: 11_800
    assert security.read_session(token) is None


def test_activity_extends_only_a_valid_session_and_preserves_csrf(client, monkeypatch):
    headers = sign_in(client, LEARNER)
    original = client.cookies.get(SESSION_COOKIE)
    issued_at = security.read_session(original)['exp'] - 1800
    clock = SimpleNamespace(time=lambda: issued_at + 1799, monotonic=time.monotonic)
    monkeypatch.setattr(security, 'time', clock)
    monkeypatch.setattr('app.auth.time', clock)

    assert client.get(ROOT + '/auth/me').json()['expires_in'] == 1
    assert client.cookies.get(SESSION_COOKIE) == original
    assert client.post(ROOT + '/auth/activity').status_code == 403
    assert client.cookies.get(SESSION_COOKIE) == original

    renewed = client.post(ROOT + '/auth/activity', headers=headers)
    assert renewed.status_code == 200
    assert renewed.json()['expires_in'] == 1800
    assert 'Max-Age=1800' in renewed.headers['set-cookie']
    assert client.get(ROOT + '/auth/me').json()['csrf_token'] == headers['X-CSRF-Token']

    clock.time = lambda: issued_at + 3598
    assert client.get(ROOT + '/auth/me').status_code == 200
    clock.time = lambda: issued_at + 3599
    assert client.post(ROOT + '/auth/activity', headers=headers).status_code == 401
    assert client.get(ROOT + '/auth/me').status_code == 401


def test_csrf_is_bound_to_session_and_private_results_are_not_cached(client):
    headers = sign_in(client, LEARNER)
    with TestClient(app) as second:
        other = sign_in(second, LEARNER)
        url = f'{RESULTS}/{uuid4()}'
        assert second.put(url, json=ROUND, headers=headers).status_code == 403
        assert client.get(RESULTS).json() == []
        assert second.put(url, json=ROUND, headers=other).status_code == 204
        for path in (RESULTS, ROOT + '/learning/progress'):
            response = client.get(path)
            assert response.status_code == 200
            assert {'private', 'no-store'} <= set(response.headers['cache-control'].split(', '))


def test_review_history_limit_validation_and_independent_owners(client):
    headers = sign_in(client, LEARNER)
    for index in range(11):
        url = f'{RESULTS}/{uuid4()}'
        assert client.put(url, headers=headers, json={**ROUND, 'score': index}).status_code == 204
    history = client.get(RESULTS).json()
    assert len(history) == len({row['score'] for row in history}) == 10
    for invalid in ({'mode': 'other'}, {'score': 1000001}, {'mistakes': -1}, {'seconds': -1}):
        assert client.put(f'{RESULTS}/{uuid4()}', headers=headers,
                          json={**ROUND, **invalid}).status_code == 422
    assert client.get(RESULTS).json() == history
    with TestClient(app) as other:
        assert other.put(url, headers=sign_in(other), json=ROUND).status_code == 204
        assert other.get(RESULTS).json() == [ROUND]
    assert client.get(RESULTS).json() == history


def test_dictionary_literal_filters_and_query_boundaries(client):
    for term in ('%', '_', 'a' * 200):
        response = client.get(ROOT + '/signs', params={'q': term})
        assert response.status_code == 200 and response.json() == []
    for params in ({'q': 'a' * 201}, {'region': 'a' * 121}, {'limit': 0}):
        assert client.get(ROOT + '/signs', params=params).status_code == 422
    assert client.get(ROOT + '/signs', params={'q': 'Xin', 'region': 'Nam'}).json()[0]['id'] == 2


@pytest.mark.parametrize('path', ['/predict/video', '/video/predict'])
def test_video_type_and_size_limits(monkeypatch, path):
    # Exercise the production size guard with a small temporary threshold.
    monkeypatch.setattr(gesture, 'MAX_VIDEO_BYTES', 4)
    with TestClient(app) as browser:
        for name, status in [('sample.txt', 415), ('sample.mp4', 413)]:
            response = browser.post(ROOT + '/gesture' + path, files={'video_file': (name, b'12345')})
            assert response.status_code == status


def test_invalid_feature_width_and_empty_hands():
    model = gesture.get_classifier()
    with TestClient(app) as browser:
        for width, code in [(model.input_size - 1, 422), (model.input_size, 200)]:
            response = browser.post(ROOT + '/gesture/predict',
                                    json={'sequence': [[0.0] * width] * model.seq_len})
            assert response.status_code == code
        assert response.json()['label_id'] == '-1'
        assert response.json()['confidence'] == 0
