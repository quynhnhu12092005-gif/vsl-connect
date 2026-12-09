from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from test_backend import client
from test_rooms import create, sign_in


def test_room_invites_messages_review_links_and_blocking(client):
    owner = sign_in(client)
    room, host = create(client, owner)
    code = room['room']['code']
    guest_id = str(uuid4())
    kickless_invite = {'code': code, 'client_id': host, 'target_id': guest_id}
    root = '/api/v1/friends'
    with TestClient(app) as guest:
        learner = sign_in(guest, 'learner@example.com')
        assert client.post(f'{root}/invite', headers=owner, json=kickless_invite).status_code == 404
        assert guest.post('/api/v1/rooms/join', headers=learner, json={'code': code, 'client_id': guest_id}).status_code == 200
        assert guest.post(f'{root}/invite', headers=learner, json=kickless_invite).status_code == 403
        assert client.post(f'{root}/invite', json=kickless_invite).status_code == 403
        assert client.post(f'{root}/invite', headers=owner, json=kickless_invite).json() == {'status': 'pending'}
        assert client.post(f'{root}/invite', headers=owner, json=kickless_invite).status_code == 200
        assert len(guest.get(root).json()['incoming']) == 1
        assert client.post(f'{root}/2/messages', headers=owner, json={'body': 'Xin chào'}).status_code == 403
        assert client.post(f'{root}/2/decision', headers=owner, json={'action': 'accept'}).status_code == 403
        assert guest.post(f'{root}/1/decision', headers=learner, json={'action': 'accept'}).status_code == 204
        assert client.post(f'{root}/2/messages', headers=owner, json={'body': '   '}).status_code == 422
        assert client.post(f'{root}/2/messages', headers=owner, json={'body': 'Xin chào'}).status_code == 201
        review = guest.post(f'{root}/1/messages', headers=learner, json={'kind': 'review', 'body': 'https://example.test'})
        assert review.status_code == 201 and review.json()['body'] == '/on-tap'
        thread = guest.get(f'{root}/1/messages').json()['items']
        assert [(item['body'], item['own']) for item in thread] == [('Xin chào', False), ('/on-tap', True)]
        assert guest.get(f'{root}/1/messages', params={'after': thread[0]['id']}).json()['items'] == thread[1:]
        assert client.post(f'{root}/2/block', headers=owner).status_code == 204
        assert guest.get(f'{root}/1/messages').status_code == 403
        assert guest.post(f'{root}/1/messages', headers=learner, json={'body': 'Xin chào'}).status_code == 403
        assert client.post(f'{root}/invite', headers=owner, json=kickless_invite).status_code == 403
        assert [person['id'] for person in client.get(root).json()['blocked']] == [2]
        assert not guest.get(root).json()['friends']
        assert client.delete(f'{root}/2/block', headers=owner).status_code == 204
        assert guest.get(f'{root}/1/messages').status_code == 403


def test_incoming_request_can_be_declined_and_outgoing_request_cancelled(client):
    owner = sign_in(client)
    room, host = create(client, owner)
    code = room['room']['code']
    guest_id = str(uuid4())
    payload = {'code': code, 'client_id': host, 'target_id': guest_id}
    root = '/api/v1/friends'
    with TestClient(app) as guest:
        learner = sign_in(guest, 'learner@example.com')
        assert guest.post('/api/v1/rooms/join', headers=learner, json={'code': code, 'client_id': guest_id}).status_code == 200
        assert client.post(f'{root}/invite', headers=owner, json=payload).status_code == 200
        assert client.post(f'{root}/2/decision', headers=owner, json={'action': 'cancel'}).status_code == 204
        assert not guest.get(root).json()['incoming']
        assert client.post(f'{root}/invite', headers=owner, json=payload).status_code == 200
        assert guest.post(f'{root}/1/decision', headers=learner, json={'action': 'decline'}).status_code == 204
        assert client.post(f'{root}/invite', headers=owner, json=payload).status_code == 429
