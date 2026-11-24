import base64
import hashlib
import hmac
import json
import time

import pytest
from elevenlabs.speech_engine.resource import SpeechEngineResource
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import create_app
from .conftest import FakeSearch

HEADERS = {'x-swtchbrd': '1'}


def jwt(key):
    def encode(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b'=').decode()
    payload = {'iss': 'https://api.elevenlabs.io/convai/speech-engine', 'sub': 'convai_speech_engine_upstream', 'iat': time.time(), 'exp': time.time() + 60}
    body = encode({'alg': 'HS256', 'typ': 'JWT'}) + '.' + encode(payload)
    signature = hmac.new(hashlib.sha256(key.encode()).digest(), body.encode(), hashlib.sha256).digest()
    return body + '.' + base64.urlsafe_b64encode(signature).rstrip(b'=').decode()


def setup(system):
    settings, _, _ = system
    settings.elevenlabs_api_key = 'test-key'
    settings.elevenlabs_engine_id = 'seng_test'
    settings.enable_voice = True
    return create_app(settings, FakeSearch())


def test_session_isolation_and_custom_header(system):
    app = setup(system)
    with TestClient(app) as client:
        assert client.post('/api/sessions', json={}).status_code == 403
        response = client.post('/api/sessions', json={'scenario': 'maya'}, headers=HEADERS)
        sid = response.json()['session']['id']
        assert client.get('/api/sessions/' + sid).status_code == 200
        client.cookies.clear()
        assert client.get('/api/sessions/' + sid).status_code == 404
        assert client.post(f'/api/sessions/{sid}/voice/token', json={}, headers=HEADERS).status_code == 404


def test_chat_api_stream_and_persistence(system):
    app = setup(system)
    with TestClient(app) as client:
        sid = client.post('/api/sessions', json={}, headers=HEADERS).json()['session']['id']
        response = client.post(f'/api/sessions/{sid}/chat', json={'text': 'Refund maya@example.com 4242', 'request_id': 'request-123'}, headers=HEADERS)
        events = [json.loads(line) for line in response.text.splitlines()]
        assert events[0]['kind'] == 'start'
        assert events[-1]['kind'] == 'done'
        assert any(e['kind'] == 'delta' for e in events)
        snapshot = client.get('/api/sessions/' + sid).json()
        assert snapshot['session']['state'] == 'AWAITING_CONFIRMATION'


def test_voice_rejects_unsigned_connection(system):
    app = setup(system)
    with TestClient(app) as client:
        class Wrapper:
            def get_headers(self):
                return {'xi-api-key': 'test-key'}
        app.state.voice.engine = SpeechEngineResource('seng_test', Wrapper())
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/ws/elevenlabs'):
                pass


def test_real_sdk_voice_protocol_uses_chat_pending_state(system):
    app = setup(system)
    with TestClient(app) as client:
        class Wrapper:
            def get_headers(self):
                return {'xi-api-key': 'test-key'}
        app.state.voice.engine = SpeechEngineResource('seng_test', Wrapper())
        sid = client.post('/api/sessions', json={}, headers=HEADERS).json()['session']['id']
        client.post(f'/api/sessions/{sid}/chat', json={'text': 'Refund maya@example.com 4242', 'request_id': 'request-123'}, headers=HEADERS)
        grant = app.state.store.grant(sid)
        headers = {'x-elevenlabs-speech-engine-authorization': jwt('test-key'), 'x-swtchbrd-grant': grant}
        with client.websocket_connect('/ws/elevenlabs', headers=headers) as ws:
            ws.send_json({'type': 'init', 'conversation_id': 'conv_test'})
            ws.send_json({'type': 'ping'})
            assert ws.receive_json()['type'] == 'pong'
            ws.send_json({'type': 'user_transcript', 'event_id': 1, 'user_transcript': [{'role': 'user', 'content': 'confirm refund'}]})
            output = ''
            while True:
                packet = ws.receive_json()
                assert packet['event_id'] == 1
                output += packet['content']
                if packet['is_final']:
                    break
            assert 'refund is confirmed' in output
            ws.send_json({'type': 'close'})
        snapshot = client.get('/api/sessions/' + sid).json()
        assert len(snapshot['refunds']) == 1
        assert snapshot['messages'][-1]['channel'] == 'voice'


def test_access_code_gates_session_creation(system):
    app = setup(system)
    system[0].demo_access_code = 'evaluator-only'
    with TestClient(app) as client:
        assert client.post('/api/sessions', json={}, headers=HEADERS).status_code == 403
        assert client.post('/api/sessions', json={'access_code': 'evaluator-only'}, headers=HEADERS).status_code == 200


def test_provider_keys_alone_do_not_enable_paid_calls(system):
    settings = system[0]
    settings.anthropic_api_key = 'inherited-test-key'
    settings.elevenlabs_api_key = 'inherited-test-key'
    settings.elevenlabs_engine_id = 'seng_test'
    settings.enable_live_ai = False
    settings.enable_voice = False
    app = create_app(settings, FakeSearch())
    with TestClient(app) as client:
        assert client.get('/api/health').json()['mode'] == 'fixture'
        assert client.get('/api/health').json()['voice_configured'] is False


def test_sdk_interruption_cancels_stream_and_preserves_session(system):
    app = setup(system)
    with TestClient(app) as client:
        class Wrapper:
            def get_headers(self):
                return {'xi-api-key': 'test-key'}
        app.state.voice.engine = SpeechEngineResource('seng_test', Wrapper())
        sid = client.post('/api/sessions', json={}, headers=HEADERS).json()['session']['id']
        grant = app.state.store.grant(sid)
        headers = {'x-elevenlabs-speech-engine-authorization': jwt('test-key'), 'x-swtchbrd-grant': grant}
        with client.websocket_connect('/ws/elevenlabs', headers=headers) as ws:
            ws.send_json({'type': 'init', 'conversation_id': 'conv_interrupt'})
            ws.send_json({'type': 'user_transcript', 'event_id': 1, 'user_transcript': [{'role': 'user', 'content': 'I was charged twice'}]})
            first = ws.receive_json()
            assert first['event_id'] == 1 and not first['is_final']
            ws.send_json({'type': 'user_transcript', 'event_id': 2, 'user_transcript': [{'role': 'user', 'content': 'I was charged twice'}, {'role': 'user', 'content': 'Refund maya@example.com 4242'}]})
            while True:
                packet = ws.receive_json()
                if packet['event_id'] == 2 and packet['is_final']:
                    break
            ws.send_json({'type': 'close'})
        state = app.state.store.snapshot(sid)
        assert state['session']['state'] == 'AWAITING_CONFIRMATION'
        assert any(m['status'] == 'interrupted' for m in state['messages'])
        assert not state['refunds']
