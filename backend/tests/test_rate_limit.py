from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.rate_limit import RateLimiter
from .conftest import FakeSearch

HEADERS = {'x-swtchbrd': '1'}


def test_sliding_window_bounds_and_recovers():
    now = [0.0]
    limiter = RateLimiter(60, 2, lambda: now[0])
    assert limiter.check(('a', 'chat'), 2) is None
    now[0] = 30
    assert limiter.check(('a', 'chat'), 2) is None
    assert limiter.check(('a', 'chat'), 2) == (429, 30)
    assert limiter.check(('b', 'chat'), 2) is None
    assert limiter.check(('c', 'chat'), 2)[0] == 503
    assert len(limiter.buckets) == 2
    now[0] = 60
    assert limiter.check(('a', 'chat'), 2) is None
    now[0] = 121
    assert limiter.check(('c', 'chat'), 2) is None
    assert len(limiter.buckets) == 1


def test_http_limits_count_failed_access_and_ignore_spoofed_forwarding(system):
    config, _, _ = system
    config.rate_session_limit = 2
    config.demo_access_code = 'test-access'
    app = create_app(config, FakeSearch())
    with TestClient(app, client=('192.0.2.10', 1234)) as client:
        assert client.post('/api/sessions', json={}, headers=HEADERS).status_code == 403
        assert client.post('/api/sessions', json={}, headers=HEADERS).status_code == 403
        limited = client.post('/api/sessions', json={'access_code': 'test-access'}, headers={**HEADERS, 'x-forwarded-for': '192.0.2.20'})
        assert limited.status_code == 429 and int(limited.headers['retry-after']) > 0
        assert client.get('/api/health').status_code == 200
        with TestClient(app, client=('192.0.2.20', 1234)) as other:
            assert other.post('/api/sessions', json={'access_code': 'test-access'}, headers=HEADERS).status_code == 200


def test_chat_and_token_limits_precede_work_and_survive_session_rotation(system):
    config, _, _ = system
    config.rate_chat_limit = config.rate_voice_token_limit = 1
    app = create_app(config, FakeSearch())
    now = [0.0]
    app.state.rate_limiter.clock = lambda: now[0]
    with TestClient(app) as client:
        sid = client.post('/api/sessions', json={}, headers=HEADERS).json()['session']['id']
        other = client.post('/api/sessions', json={}, headers=HEADERS).json()['session']['id']
        body = {'text': 'I was charged twice', 'request_id': 'request-123'}
        assert client.post(f'/api/sessions/{sid}/chat', json=body, headers=HEADERS).status_code == 200
        assert client.post(f'/api/sessions/{other}/chat', json=body, headers=HEADERS).status_code == 429
        assert not app.state.store.history(other)
        app.state.voice.token = AsyncMock(return_value={'token': 'mock-token'})
        assert client.post(f'/api/sessions/{sid}/voice/token', headers=HEADERS).status_code == 200
        assert client.post(f'/api/sessions/{other}/voice/token', headers=HEADERS).status_code == 429
        assert app.state.voice.token.call_count == 1
        now[0] = 61
        assert client.post(f'/api/sessions/{other}/chat', json=body, headers=HEADERS).status_code == 200
