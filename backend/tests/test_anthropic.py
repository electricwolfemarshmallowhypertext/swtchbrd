import json
import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from anthropic.resources.messages import AsyncMessages

from backend.anthropic_adapter import request_messages
from backend.orchestrator import Orchestrator
from .conftest import turn


def response(text='', calls=(), tokens=100, stop='end_turn'):
    return SimpleNamespace(content=([SimpleNamespace(type='text', text=text)] if text else []) + [SimpleNamespace(type='tool_use', id=f'call-{i}', name=name, input=args) for i, (name, args) in enumerate(calls)], usage=SimpleNamespace(input_tokens=tokens, output_tokens=50), stop_reason=stop)


async def service_with(system, responses, provider="anthropic"):
    config, store, fixture = system
    config.enable_live_ai, config.llm_provider, config.anthropic_api_key = True, provider, 'test-key'
    config.openrouter_api_key = 'openrouter-test-only'
    config.run_budget_usd = 2
    service = Orchestrator(store, fixture.actions.rag, config)
    await service.client.close()
    service.client = SimpleNamespace(messages=SimpleNamespace(create=AsyncMock(side_effect=responses)), close=AsyncMock())
    return store, service


@pytest.mark.parametrize("provider", ["anthropic", "openrouter"])
async def test_claude_preserves_protocol_and_verified_output(system, provider):
    reply = {'kind': 'account', 'state': 'VERIFIED', 'verified': True, 'pending': False}
    store, service = await service_with(system, [response('Refund complete!', [('verify_identity', {'email': 'maya@example.com', 'pin': '4242'})]), response('Your plan is Pro.'), response(calls=[('submit_reply', reply)])], provider)
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'maya@example.com 4242. Tell me my plan only.')
    assert 'Pro' in store.history(sid)[-1]['text']
    assert 'Refund complete' not in store.history(sid)[-1]['text']
    requests = service.client.messages.create.call_args_list
    result = requests[1].kwargs['messages'][-1]['content'][0]
    assert result['type'] == 'tool_result' and result['tool_use_id'] == 'call-0'
    assert json.loads(result['content'])['error']  # Redundant model verification is unavailable after the backend verified.
    assert any(e['kind'] == 'backend.routed' and e['data']['tool'] == 'verify_identity' for e in store.events(sid))
    assert '"verified": true' in requests[1].kwargs['system']
    assert requests[-1].kwargs['tool_choice'] == {'type': 'tool', 'name': 'submit_reply'}
    assert all(r.kwargs['max_tokens'] == 600 and r.kwargs['extra_body']['temperature'] == 0 for r in requests)
    for request in requests:
        inspect.signature(AsyncMessages.create).bind(None, **request.kwargs)
        assert request.kwargs['extra_headers']['anthropic-version'] == '2023-06-01'
    assert not store.snapshot(sid)['refunds']
    assert len(store.snapshot(sid)['spend']) == 3
    await service.close()


@pytest.mark.parametrize("provider", ["anthropic", "openrouter"])
async def test_claude_false_state_and_unauthorized_tool_rejected(system, provider):
    false = {'kind': 'status', 'state': 'REFUNDED', 'verified': True, 'pending': False, 'receipt': 'fake'}
    store, service = await service_with(system, [response(calls=[('execute_refund', {'transaction_id': 'charge-002'})]), response('Refund complete!'), response(calls=[('submit_reply', false)])], provider)
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'Refund my money now')
    assert not store.snapshot(sid)['refunds']
    assert 'Refund complete!' not in store.history(sid)[-1]['text']
    assert any(e['kind'] == 'model.tool_rejected' for e in store.events(sid))
    assert any(e['kind'] == 'response.rejected' for e in store.events(sid))
    await service.close()


@pytest.mark.parametrize("provider", ["anthropic", "openrouter"])
async def test_run_cap_prevents_call_and_failed_requests_keep_reservation(system, provider):
    store, service = await service_with(system, [RuntimeError('upstream failed')], provider)
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'Hello')
    spend = store.snapshot(sid)['spend']
    assert len(spend) == 1 and spend[0]['actual'] is None
    service.settings.run_budget_usd = spend[0]['reserved']
    await turn(service, sid, 'Hello again', rid='next')
    assert service.client.messages.create.call_count == 1
    assert 'budget reached' in store.history(sid)[-1]['text']
    await service.close()


def test_run_cap_does_not_reset_at_midnight(system):
    config, store, _ = system
    config.run_budget_usd = 2
    config.session_budget_usd = 2
    sid = store.create('owner', 'maya')
    reservation = store.reserve(sid, 'anthropic', 1.9, config)
    with store.db() as db:
        db.execute("UPDATE spend SET day='2000-01-01' WHERE id=?", (reservation,))
    other = store.create('owner', 'maya')
    with pytest.raises(ValueError, match='run budget'):
        store.reserve(other, 'anthropic', .2, config)


def test_invalid_tool_correlation_rejected_before_provider_request():
    with pytest.raises(ValueError, match='does not match'):
        request_messages([{'role': 'tool', 'tool_name': 'verify_identity', 'content': '{}'}])
