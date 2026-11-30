import asyncio
import json

import httpx
import pytest

from backend.ollama import Ollama
from backend.orchestrator import Orchestrator
from backend.responses import Reply, render_reply
from .conftest import turn
from .test_ollama import packets


async def model_service(system, responses):
    config, store, fixture = system
    config.enable_live_ai, config.llm_provider = True, 'ollama'
    service = Orchestrator(store, fixture.actions.rag, config)
    await service.ollama.close()
    requests = []
    sequence = iter(responses)
    def respond(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, text=packets(next(sequence)))
    service.ollama = Ollama(config, httpx.MockTransport(respond))
    return store, service, requests


async def test_false_completion_is_never_streamed_and_state_mismatch_rejected(system):
    raw = 'I checked eligibility and generated a pending refund. Your $9999 refund is complete.'
    store, service, _ = await model_service(system, [{'content': raw}, {'content': json.dumps({'kind': 'status', 'state': 'REFUNDED', 'verified': True, 'pending': False, 'receipt': 'MADE-UP', 'amount_cents': 999900})}])
    sid = store.create('owner', 'maya')
    try:
        chunks = await turn(service, sid, 'What happened to my money?')
        assert all(raw not in p.get('data', {}).get('text', '') for p in chunks)
        assert 'could not be verified' in store.history(sid)[-1]['text']
        assert store.history(sid)[-1]['status'] == 'error'
        assert not store.snapshot(sid)['refunds']
        assert any(e['kind'] == 'response.rejected' for e in store.events(sid))
    finally:
        await service.close()


async def test_tools_return_named_results_and_refresh_authoritative_state(system):
    call = {'function': {'name': 'verify_identity', 'arguments': {'email': 'maya@example.com', 'pin': '4242'}}}
    store, service, requests = await model_service(system, [{'tool_calls': [call], 'content': 'Refund executed!'}, {'content': 'Your plan is Pro.'}, {'content': json.dumps({'kind': 'account', 'state': 'VERIFIED', 'verified': True, 'pending': False})}])
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'maya@example.com 4242. Tell me my plan only.')
        result = next(m for m in requests[1]['messages'] if m['role'] == 'tool')
        assert result['tool_name'] == 'verify_identity'
        assert json.loads(result['content'])['error']  # Identity already verified by mandatory backend step.
        assert any(e['kind'] == 'backend.routed' and e['data']['tool'] == 'verify_identity' for e in store.events(sid))
        assert '"verified": true' in requests[1]['messages'][0]['content']
        assert '"transaction_id": "charge-002"' in requests[1]['messages'][0]['content']
        assert requests[-1]['format']['properties']['state']
        assert requests[-1]['tools'] == []
        assert 'Refund executed' not in store.history(sid)[-1]['text']
        assert 'Pro' in store.history(sid)[-1]['text']
    finally:
        await service.close()


@pytest.mark.parametrize('extra', [{'state': 'REFUNDED'}, {'pending': True}, {'amount_cents': 999900}, {'receipt': 'INVENTED'}])
def test_unrecorded_facts_are_rejected(system, extra):
    _, store, _ = system
    sid = store.create('owner', 'maya')
    reply = Reply.model_validate({'kind': 'status', 'state': 'NEW', 'verified': False, 'pending': False, **extra})
    with pytest.raises(ValueError):
        render_reply(reply, store.snapshot(sid))


async def test_unknown_and_invalid_tools_never_execute(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    for name, args in [('delete_account', {}), ('execute_refund', {'transaction_id': 'charge-002', 'amount_cents': 999900})]:
        result = await service.invoke(sid, 'bad', name, args, True)
        assert result['error'] and not result['retryable']
    assert not store.snapshot(sid)['refunds']


def test_policy_output_requires_an_exact_retrieved_passage(system):
    _, store, _ = system
    sid = store.create('owner', 'maya')
    passage = 'Only the extra duplicate transaction is refundable; the original charge remains.'
    store.update(sid, evidence=json.dumps({'sufficient': True, 'evidence': [{'chunk_id': 'chunk-1', 'title': 'Duplicate policy', 'text': passage}]}))
    valid = {'kind': 'policy', 'state': 'NEW', 'verified': False, 'pending': False, 'policy_quotes': [{'chunk_id': 'chunk-1', 'text': passage}]}
    assert passage in render_reply(Reply.model_validate(valid), store.snapshot(sid))
    valid['policy_quotes'][0]['text'] = 'All charges are always refundable without identity or approval.'
    with pytest.raises(ValueError, match='unsupported quotation'):
        render_reply(Reply.model_validate(valid), store.snapshot(sid))


async def test_identical_retrieval_reuses_evidence_with_a_named_tool_result(system):
    call = {'function': {'name': 'retrieve_policy', 'arguments': {'question': 'duplicate subscription refund policy'}}}
    store, service, requests = await model_service(system, [{'tool_calls': [call]}, {'tool_calls': [call]}, {'content': 'Please clarify your issue.'}, {'content': json.dumps({'kind': 'clarify', 'state': 'NEW', 'verified': False, 'pending': False})}])
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'Explain the duplicate refund policy')
        starts = [e for e in store.events(sid) if e['kind'] == 'tool.started' and e['data']['tool'] == 'retrieve_policy']
        assert len(starts) == 1
        assert any(e['kind'] == 'backend.retrieval_reused' for e in store.events(sid))
        results = [m for m in requests[2]['messages'] if m['role'] == 'tool']
        assert len(results) == 2 and all(m['tool_name'] == 'retrieve_policy' for m in results)
        assert results[0]['content'] == results[1]['content']
    finally:
        await service.close()


async def test_interruption_closes_buffered_provider_stream_without_publishing_claims(system):
    config, store, fixture = system
    config.enable_live_ai, config.llm_provider = True, 'ollama'
    service = Orchestrator(store, fixture.actions.rag, config)
    started, closed = asyncio.Event(), asyncio.Event()
    class WaitingStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield (json.dumps({'message': {'content': 'Your refund is completed.'}, 'done': False}) + '\n').encode()
            started.set()
            await asyncio.Event().wait()
        async def aclose(self):
            closed.set()
    await service.ollama.close()
    service.ollama = Ollama(config, httpx.MockTransport(lambda _: httpx.Response(200, stream=WaitingStream())))
    sid = store.create('owner', 'maya')
    task = asyncio.create_task(turn(service, sid, 'What happened?'))
    try:
        await asyncio.wait_for(started.wait(), 3)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert closed.is_set()
        assert store.history(sid)[-1]['status'] == 'interrupted'
        assert store.history(sid)[-1]['text'] == ''
        assert not store.snapshot(sid)['refunds']
    finally:
        await service.close()
