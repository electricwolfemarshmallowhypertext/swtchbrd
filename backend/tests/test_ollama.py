import json

import httpx
import pytest

from backend.config import Settings
from backend.ollama import Ollama
from backend.orchestrator import Orchestrator
from .conftest import turn


def packets(*messages, done=True):
    data = [{'message': message, 'done': False} for message in messages]
    if done:
        data.append({'message': {'content': ''}, 'done': True, 'done_reason': 'stop', 'prompt_eval_count': 100, 'eval_count': 12, 'total_duration': 1000000})
    return '\n'.join(json.dumps(item) for item in data)


async def test_stream_preserves_tool_protocol_and_hides_private_thinking():
    captured = []
    call = {'function': {'index': 0, 'name': 'retrieve_policy', 'arguments': {'question': 'refund policy'}}}
    def respond(request):
        captured.append(json.loads(request.content))
        return httpx.Response(200, text=packets({'thinking': 'PRIVATE'}, {'content': 'Checking '}, {'content': 'policy.', 'tool_calls': [call]}))
    client = Ollama(Settings(_env_file=None), httpx.MockTransport(respond))
    try:
        events = [event async for event in client.stream([{'role': 'user', 'content': 'Refund policy?'}], [])]
        assert ''.join(event['text'] for event in events if event['kind'] == 'text') == 'Checking policy.'
        assert events[-1]['message']['tool_calls'] == [call]
        assert events[-1]['usage']['prompt_eval_count'] == 100
        assert captured[0]['stream'] is True and captured[0]['think'] is False
    finally:
        await client.close()


async def test_truncated_stream_is_an_error_not_a_completed_reply():
    client = Ollama(Settings(_env_file=None), httpx.MockTransport(lambda _: httpx.Response(200, text=packets({'content': 'Partial'}, done=False))))
    try:
        with pytest.raises(RuntimeError, match='without a final result'):
            _ = [event async for event in client.stream([], [])]
    finally:
        await client.close()


@pytest.mark.parametrize('url', ['https://ollama.com', 'http://example.com:11434', 'http://user:secret@localhost:11434'])
def test_remote_or_credentialed_ollama_endpoint_is_rejected(url):
    with pytest.raises(ValueError, match='local HTTP'):
        Ollama(Settings(_env_file=None, ollama_url=url))


async def test_guessed_demo_credentials_are_blocked_before_identity_mutation(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    store.message(sid, 'user', 'I was charged twice', 'chat')
    result = await service.invoke(sid, 'guess', 'verify_identity', {'email': 'maya@example.com', 'pin': '4242'})
    assert 'error' in result and not store.session(sid)['verified']
    assert store.events(sid)[-1]['kind'] == 'tool.failed'


async def test_confirmation_cannot_authorize_eligibility_first_created_in_same_turn(system):
    config, store, old = system
    config.enable_live_ai, config.llm_provider = True, 'ollama'
    service = Orchestrator(store, old.actions.rag, config)
    tools = [('verify_identity', {'email': 'maya@example.com', 'pin': '4242'}), ('retrieve_policy', {'question': 'duplicate charge refund'}), ('check_eligibility', {'transaction_id': 'charge-002'}), ('execute_refund', {'transaction_id': 'charge-002'})]
    responses = iter([packets({'tool_calls': [{'function': {'name': name, 'arguments': args}}]}) for name, args in tools] + [packets({'content': 'Please confirm the proposed refund.'})])
    await service.ollama.close()
    service.ollama = Ollama(config, httpx.MockTransport(lambda _: httpx.Response(200, text=next(responses))))
    sid = store.create('owner', 'maya')
    store.message(sid, 'user', 'maya@example.com 4242', 'chat')
    try:
        await turn(service, sid, 'confirm refund')
        assert not store.session(sid)['pending']
        assert not store.snapshot(sid)['refunds']
        assert not any(event['kind'] == 'tool.started' and event['data']['tool'] == 'execute_refund' for event in store.events(sid))
        assert 'no pending refund proposal' in store.history(sid)[-1]['text']
        usage = [event for event in store.events(sid) if event['kind'] == 'llm.usage']
        assert not usage
        assert not store.snapshot(sid)['spend']
    finally:
        await service.close()


async def test_ollama_outage_reports_failure_without_fixture_or_paid_fallback(system):
    config, store, old = system
    config.enable_live_ai, config.llm_provider = True, 'ollama'
    config.anthropic_api_key = 'must-not-be-used'
    service = Orchestrator(store, old.actions.rag, config)
    assert service.client is None
    await service.ollama.close()
    service.ollama = Ollama(config, httpx.MockTransport(lambda _: httpx.Response(503, text='Unavailable')))
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'I need a refund')
        assert store.history(sid)[-1]['status'] == 'error'
        assert not store.snapshot(sid)['refunds']
        assert not store.snapshot(sid)['spend']
        assert not any(event['kind'] == 'llm.usage' for event in store.events(sid))
    finally:
        await service.close()


async def test_receipt_followup_uses_recorded_context_without_offering_tools(system):
    config, store, fixture = system
    sid = store.create('owner', 'maya')
    await turn(fixture, sid, 'Refund please. maya@example.com 4242', 'prepare')
    await turn(fixture, sid, 'confirm refund', 'approve')
    receipt = store.snapshot(sid)['refunds'][0]
    config.enable_live_ai, config.llm_provider = True, 'ollama'
    service = Orchestrator(store, fixture.actions.rag, config)
    requests = []
    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, text=packets({'content': json.dumps({'kind': 'status', 'state': 'REFUNDED', 'verified': True, 'pending': False, 'receipt': receipt['receipt']})}))
    await service.ollama.close()
    service.ollama = Ollama(config, httpx.MockTransport(respond))
    before = len([event for event in store.events(sid) if event['kind'] == 'tool.started'])
    try:
        await turn(service, sid, 'What is the reference for that same refund?', 'followup')
        assert requests[0]['tools'] == []
        assert receipt['receipt'] in requests[0]['messages'][0]['content']
        assert receipt['receipt'] in store.history(sid)[-1]['text']
        assert store.snapshot(sid)['refunds'] == [receipt]
        assert len([event for event in store.events(sid) if event['kind'] == 'tool.started']) == before
    finally:
        await service.close()
