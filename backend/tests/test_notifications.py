from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from test_backend import client
from test_rooms import create, sign_in


ROOT = '/api/v1/notifications'


def items(browser):
    result = browser.get(ROOT)
    assert result.status_code == 200
    assert 'no-store' in result.headers['Cache-Control']
    return result.json()['items']


def test_friend_inbox_visibility_and_delivery(client):
    assert client.get(ROOT).status_code == 401
    owner = sign_in(client)
    initial, host = create(client, owner)
    code = initial['room']['code']
    with TestClient(app) as guest:
        learner = sign_in(guest, 'learner@example.com')
        assert not items(guest)
        target = str(uuid4())
        assert guest.post('/api/v1/rooms/join', headers=learner,
                          json=dict(code=code, client_id=target)).status_code == 200
        invite = dict(code=code, client_id=host, target_id=target)
        assert client.post('/api/v1/friends/invite', headers=owner, json=invite).status_code == 200
        assert [n['kind'] for n in items(guest)] == ['request']
        assert guest.post('/api/v1/friends/1/decision', headers=learner,
                          json={'action': 'accept'}).status_code == 204
        assert items(client)[0]['kind'] == 'accepted'
        create(client, owner, 'private')
        assert not items(guest)
        public, host = create(client, owner)
        room = items(guest)[0]
        code = public['room']['code']
        assert room['room']['code'] == code and room['room']['count'] == 1
        ids = {'ids': [room['id']]}
        assert guest.post(ROOT + '/read', json=ids).status_code == 403
        assert client.post(ROOT + '/read', headers=owner, json=ids).status_code == 204
        assert not items(guest)[0]['is_read']
        assert guest.post(ROOT + '/read', headers=learner, json=ids).status_code == 204
        assert items(guest)[0]['is_read']
        assert client.post(f'/api/v1/rooms/{code}/leave', headers=owner,
                           json={'client_id': host}).is_success
        assert not items(guest)
        for body in ('private-one', 'private-two'):
            assert client.post('/api/v1/friends/2/messages', headers=owner,
                               json={'body': body}).status_code == 201
        assert [n['kind'] for n in items(guest)] == ['message']
        assert 'private-two' not in guest.get(ROOT).text
        assert guest.put(ROOT + '/settings', json={'room': False}).status_code == 403
        assert guest.put(ROOT + '/settings', headers=learner, json={'room': False}).json()['room'] is False
        create(client, owner)
        assert [n['kind'] for n in items(guest)] == ['message']
        assert client.post('/api/v1/friends/2/block', headers=owner).status_code == 204
        assert not items(guest) and not items(client)
