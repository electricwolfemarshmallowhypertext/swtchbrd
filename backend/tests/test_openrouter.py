import asyncio
import json

import httpx2
import pytest

from backend.anthropic_adapter import anthropic_round
from backend.orchestrator import Orchestrator
from .conftest import turn


async def wire_service(system, handler):
    config, store, fixture = system
    config.enable_live_ai = True
    config.llm_provider = 'openrouter'
    config.openrouter_api_key = 'openrouter-test-only'
    config.anthropic_api_key = 'must-never-be-sent'
    config.run_budget_usd = 2
    service = Orchestrator(store, fixture.actions.rag, config)
    await service.client._client.aclose()
    service.client._client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return store, service


def message(content, stop='tool_use'):
    return {'id': 'msg-test', 'type': 'message', 'role': 'assistant', 'model': 'anthropic/claude-haiku-4.5', 'content': content, 'stop_reason': stop, 'stop_sequence': None, 'usage': {'input_tokens': 100, 'output_tokens': 20}}


async def test_actual_sdk_wire_auth_tool_correlation_and_usage(system, monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'environment-secret-not-for-openrouter')
    seen = []
    def handler(request):
        seen.append(json.loads(request.content))
        assert str(request.url) == 'https://openrouter.ai/api/v1/messages'
        assert request.headers['authorization'] == 'Bearer openrouter-test-only'
        assert not request.headers.get('x-api-key')
        assert 'must-never-be-sent' not in str(request.headers)
        assert 'environment-secret' not in str(request.headers)
        assert seen[-1]['model'] == 'anthropic/claude-haiku-4.5'
        assert seen[-1]['provider'] == {'allow_fallbacks': False, 'require_parameters': True, 'max_price': {'prompt': 1.0, 'completion': 5.0}}
        assert seen[-1]['temperature'] == 0
        assert seen[-1]['max_tokens'] == 600
        if len(seen) == 1:
            assert seen[-1]['messages'][0]['content'][0]['text'] == 'Verify maya@example.com 4242'
            content = [{'type': 'tool_use', 'id': 'call-identity', 'name': 'verify_identity', 'input': {'email': 'maya@example.com', 'pin': '4242'}}]
        else:
            assert seen[-1]['messages'][-1]['content'][0]['tool_use_id'] == 'call-identity'
            assert seen[-1]['tool_choice'] == {'type': 'tool', 'name': 'submit_reply'}
            content = [{'type': 'tool_use', 'id': 'reply', 'name': 'submit_reply', 'input': {'verified': True}}]
        return httpx2.Response(200, json=message(content))
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        history = [{'role': 'system', 'content': 'Use verified state.'}, {'role': 'user', 'content': 'Verify maya@example.com 4242'}]
        call = await anthropic_round(service, sid, 'trace', history, [])
        history += [call, {'role': 'tool', 'tool_name': 'verify_identity', 'content': '{"verified":true}'}]
        reply = await anthropic_round(service, sid, 'trace', history, [], {'type': 'object', 'properties': {'verified': {'type': 'boolean'}}})
        assert json.loads(reply['content']) == {'verified': True}
        assert len(seen) == 2
        assert all(row['provider'] == 'openrouter' and row['actual'] == pytest.approx(.0002) for row in store.snapshot(sid)['spend'])
        usage = [e['data'] for e in store.events(sid) if e['kind'] == 'llm.usage']
        assert all(u['provider'] == 'openrouter' and u['input_tokens'] == 100 and u['output_tokens'] == 20 for u in usage)
    finally:
        await service.close()


@pytest.mark.parametrize('status', [401, 402, 429, 500, 'timeout'])
async def test_upstream_failure_no_retry_or_fallback_and_retains_reservation(system, status):
    calls = []
    def handler(request):
        calls.append(request)
        assert request.url.host == 'openrouter.ai'
        if status == 'timeout':
            raise httpx2.ReadTimeout('private upstream details', request=request)
        return httpx2.Response(status, json={'error': {'message': 'private upstream details', 'type': 'api_error'}})
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'Please investigate my account')
        assert len(calls) == 1
        assert store.history(sid)[-1]['status'] == 'error'
        assert 'private' not in store.history(sid)[-1]['text']
        assert store.snapshot(sid)['spend'][0]['actual'] is None
        assert not store.snapshot(sid)['refunds']
        service.settings.run_budget_usd = store.snapshot(sid)['spend'][0]['reserved']
        await turn(service, sid, 'Try again', rid='second')
        assert len(calls) == 1
    finally:
        await service.close()


async def test_cancelled_request_keeps_reservation(system):
    entered = asyncio.Event()
    async def handler(request):
        entered.set()
        await asyncio.Event().wait()
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        task = asyncio.create_task(anthropic_round(service, sid, 'trace', [{'role': 'user', 'content': 'Hello'}], []))
        await asyncio.wait_for(entered.wait(), 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert store.snapshot(sid)['spend'][0]['actual'] is None
        assert not store.snapshot(sid)['refunds']
    finally:
        await service.close()


def test_missing_key_fails_closed_without_anthropic_fallback(system):
    config, store, fixture = system
    config.enable_live_ai, config.llm_provider = True, 'openrouter'
    config.openrouter_api_key = ''
    config.anthropic_api_key = 'existing-credit-key'
    with pytest.raises(ValueError, match='OpenRouter'):
        Orchestrator(store, fixture.actions.rag, config)
    config.enable_live_ai = False
    assert Orchestrator(store, fixture.actions.rag, config).client is None


@pytest.mark.parametrize('invalid', [False, True])
async def test_cache_usage_is_accounted_and_invalid_usage_keeps_reservation(system, invalid):
    def handler(request):
        data = message([{'type': 'text', 'text': 'Hello'}], stop='end_turn')
        data['usage'].update(cache_read_input_tokens=40, cache_creation_input_tokens=10)
        if invalid:
            data['usage']['input_tokens'] = -1
        return httpx2.Response(200, json=data)
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        if invalid:
            with pytest.raises(ValueError, match='invalid usage'):
                await anthropic_round(service, sid, 'trace', [{'role': 'user', 'content': 'Hi'}], [])
            assert store.snapshot(sid)['spend'][0]['actual'] is None
        else:
            await anthropic_round(service, sid, 'trace', [{'role': 'user', 'content': 'Hi'}], [])
            assert store.snapshot(sid)['spend'][0]['actual'] == pytest.approx(.00026)
            usage = next(e['data'] for e in store.events(sid) if e['kind'] == 'llm.usage')
            assert usage['input_tokens'] == 150
    finally:
        await service.close()


def test_health_reports_openrouter_without_revealing_key(system):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from .conftest import FakeSearch
    config, _, _ = system
    config.enable_live_ai, config.llm_provider = True, 'openrouter'
    config.openrouter_api_key = 'openrouter-test-only'
    with TestClient(create_app(config, search=FakeSearch())) as client:
        result = client.get('/api/health')
        assert result.json()['provider'] == 'openrouter'
        assert result.json()['model'] == 'anthropic/claude-haiku-4.5'
        assert 'openrouter-test-only' not in result.text
