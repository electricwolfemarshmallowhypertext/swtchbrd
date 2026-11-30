from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from anthropic import APITimeoutError, InternalServerError, RateLimitError
from elevenlabs.core.api_error import ApiError
from fastapi import HTTPException

from backend.voice import Voice
from .conftest import turn
from .test_anthropic import response, service_with


@pytest.mark.parametrize('failure', ['timeout', '429', '500'])
async def test_model_failure_preserves_receipt_and_reservation_without_retry(system, failure):
    _, store, fixture = system
    sid = store.create('owner', 'maya')
    await turn(fixture, sid, 'Refund maya@example.com 4242', 'prepare')
    await turn(fixture, sid, 'confirm refund', 'approve')
    before = store.snapshot(sid)['refunds']
    request = httpx.Request('POST', 'https://api.anthropic.com/v1/messages')
    error = APITimeoutError(request=request) if failure == 'timeout' else (RateLimitError if failure == '429' else InternalServerError)('private upstream details', response=httpx.Response(int(failure), request=request), body={'private': 'do not publish'})
    reply = {'kind': 'status', 'state': 'REFUNDED', 'verified': True, 'pending': False, 'receipt': before[0]['receipt']}
    _, service = await service_with(system, [error, response(calls=[('submit_reply', reply)])])
    try:
        await turn(service, sid, 'What is the refund reference?', 'failed')
        assert service.client.messages.create.call_count == 1
        assert store.history(sid)[-1]['status'] == 'error'
        assert 'private' not in store.history(sid)[-1]['text']
        assert store.snapshot(sid)['spend'][0]['actual'] is None
        assert store.snapshot(sid)['refunds'] == before
        await turn(service, sid, 'What is the refund reference?', 'failed')
        assert service.client.messages.create.call_count == 1
        await turn(service, sid, 'What is the refund reference?', 'explicit-retry')
        assert before[0]['receipt'] in store.history(sid)[-1]['text']
        assert store.snapshot(sid)['refunds'] == before
        assert len(store.snapshot(sid)['spend']) == 2
    finally:
        await service.close()


@pytest.mark.parametrize('failure,status', [(ApiError(status_code=429, body='private'), 429), (ApiError(status_code=500, body='private'), 503), (httpx.ReadTimeout('private'), 503)])
async def test_voice_token_failure_retains_spend_and_recovers(system, failure, status):
    settings, store, orchestrator = system
    settings.enable_voice = True
    settings.elevenlabs_engine_id = 'seng_test'
    voice = Voice(settings, store, orchestrator)
    issue = AsyncMock(side_effect=[failure, SimpleNamespace(token='mock-token')])
    voice.client = SimpleNamespace(conversational_ai=SimpleNamespace(conversations=SimpleNamespace(get_webrtc_token=issue)))
    voice.engine = SimpleNamespace(config=SimpleNamespace(call_limits=SimpleNamespace(daily_limit=20, agent_concurrency_limit=2, bursting_enabled=False), auth=SimpleNamespace(enable_auth=True), speech_engine=SimpleNamespace(request_headers={'x-swtchbrd-grant': SimpleNamespace(variable_name='secret__swtchbrd_grant')}), conversation=SimpleNamespace(max_duration_seconds=180)))
    sid = store.create('owner', 'maya')
    with pytest.raises(HTTPException) as caught:
        await voice.token(sid)
    assert caught.value.status_code == status
    assert 'private' not in caught.value.detail
    assert issue.call_count == 1
    assert store.snapshot(sid)['spend'][0]['actual'] is None
    result = await voice.token(sid)
    assert result['token'] == 'mock-token' and store.grant_session(result['grant']) == sid
    assert issue.call_count == 2 and len(store.snapshot(sid)['spend']) == 2
    assert issue.call_args.kwargs['request_options']['max_retries'] == 0
