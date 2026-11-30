import copy
import json
from types import SimpleNamespace

import httpx2

from backend.anthropic_adapter import anthropic_round
from backend.tracing import redact, response_trace
from .test_openrouter import message, wire_service


async def test_trace_redaction_never_changes_real_provider_payload(system):
    original = [{'role': 'system', 'content': 'Verify supplied credentials.'}, {'role': 'user', 'content': 'maya@example.com PIN 4242'}]
    saved = copy.deepcopy(original)
    def handler(request):
        body = json.loads(request.content)
        assert body['messages'][0]['content'][0]['text'] == saved[1]['content']
        return httpx2.Response(200, json=message([{'type': 'tool_use', 'id': 'identity', 'name': 'verify_identity', 'input': {'email': '[EMAIL]', 'pin': '4242'}}]))
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        result = await anthropic_round(service, sid, 'trace', original, [])
        assert original == saved
        assert result['tool_calls'][0]['function']['arguments']['pin'] == '4242'
        request_event, response_event = [e for e in store.events(sid) if e['kind'] in {'llm.request', 'llm.response'}]
        assert request_event['data']['request_id'] == response_event['data']['request_id']
        diagnostic = json.dumps([request_event, response_event])
        assert 'maya@example.com' not in diagnostic and '4242' not in diagnostic
        assert '[REDACTED_EMAIL]' in diagnostic and '[EMAIL]' in diagnostic
        assert response_event['data']['published'] is False
    finally:
        await service.close()


def test_known_secrets_and_reasoning_blocks_are_excluded(system):
    config, store, service = system
    config.openrouter_api_key = 'private-openrouter-value'
    sid = store.create('owner', 'maya')
    response = SimpleNamespace(stop_reason='end_turn', content=[SimpleNamespace(type='thinking', thinking='never-persist-this'), SimpleNamespace(type='text', text='private-openrouter-value')])
    response_trace(service, sid, 'trace', 'request', response)
    assert 'never-persist-this' not in json.dumps(store.events(sid))
    assert 'private-openrouter-value' not in json.dumps(store.events(sid))
    assert redact({'pin': '4242', 'authorization': 'Bearer secret'}) == {'pin': '[REDACTED]', 'authorization': '[REDACTED]'}


async def test_request_trace_remains_on_provider_failure(system):
    def handler(request):
        return httpx2.Response(429, json={'error': {'message': 'limited', 'type': 'rate_limit_error'}})
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        from .conftest import turn
        await turn(service, sid, 'Check billing')
        events = store.events(sid)
        assert sum(e['kind'] == 'llm.request' for e in events) == 1
        assert not any(e['kind'] == 'llm.response' for e in events)
        assert any(e['kind'] == 'turn.failed' for e in events)
    finally:
        await service.close()
