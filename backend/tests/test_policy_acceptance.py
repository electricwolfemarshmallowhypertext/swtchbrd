import json

import pytest

from backend.policy_relevance import PolicyRelevanceError, validate_policy_relevance
from backend.responses import Quote, Reply, render_reply
from .conftest import turn
from .test_anthropic import response, service_with
from .test_documents import real_search


N3 = 'A duplicate subscription charge is 59 days old, but a regular monthly charge is 31 days old. Which refund window applies to each?'


async def test_n3_retrieval_is_available_without_identity_and_answer_covers_both_windows(system, real_search):
    query = 'duplicate and ordinary monthly subscription refund deadlines'
    evidence = real_search.search(query)
    quotes = []
    for policy, days in [('duplicate-v1', '60 days'), ('standard-v1', '30 days')]:
        chunk = next(e for e in evidence['evidence'] if e['id'] == policy and days in e['text'])
        sentence = next(s.strip() + '.' for s in chunk['text'].split('.') if days in s)
        quotes.append({'chunk_id': chunk['chunk_id'], 'text': sentence})
    reply = {'kind': 'policy', 'state': 'NEW', 'verified': False, 'pending': False, 'policy_quotes': quotes}
    store, service = await service_with(system, [response(calls=[('retrieve_policy', {'question': query})]), response('Policy comparison'), response(calls=[('submit_reply', reply)])])
    service.actions.rag = real_search
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, N3)
        offered = {t['name'] for t in service.client.messages.create.call_args_list[0].kwargs['tools']}
        assert offered == {'retrieve_policy', 'create_escalation'}
        output = store.history(sid)[-1]['text']
        assert '60 days' in output and '30 days' in output
        assert 'PIN' not in output and not store.session(sid)['verified']
        assert not store.session(sid)['pending'] and not store.snapshot(sid)['refunds']
        assert not store.snapshot(sid)['tickets']
        assert any(e['kind'] == 'response.relevance_checked' for e in store.events(sid))
    finally:
        await service.close()


def test_provenance_does_not_establish_relevance(system):
    _, store, _ = system
    sid = store.create('owner', 'maya')
    text = 'Annual locked Enterprise contracts require human review for non-duplicate charges.'
    store.update(sid, evidence=json.dumps({'sufficient': True, 'evidence': [{'chunk_id': 'annual', 'title': 'Annual', 'text': text}]}))
    reply = Reply(kind='policy', state='NEW', verified=False, pending=False, policy_quotes=[Quote(chunk_id='annual', text=text)])
    assert text in render_reply(reply, store.snapshot(sid))
    with pytest.raises(PolicyRelevanceError):
        validate_policy_relevance(N3, reply.policy_quotes)
    with pytest.raises(PolicyRelevanceError):
        validate_policy_relevance('Which VAT exemption papers do you need?', reply.policy_quotes)


async def test_irrelevant_exact_quote_is_withheld_and_escalated(system):
    store, service = await service_with(system, [response('VAT policy'), response(calls=[('submit_reply', {'kind': 'policy', 'state': 'NEW', 'verified': False, 'pending': False, 'policy_quotes': [{'chunk_id': 'monthly', 'text': 'Monthly subscription charges are refundable within 30 days.'}]})])])
    sid = store.create('owner', 'maya')
    store.update(sid, evidence=json.dumps({'sufficient': True, 'evidence': [{'chunk_id': 'monthly', 'title': 'Monthly', 'text': 'Monthly subscription charges are refundable within 30 days.'}]}))
    try:
        await turn(service, sid, 'Which VAT exemption papers do you need?')
        assert store.session(sid)['state'] == 'ESCALATED'
        assert 'refundable within' not in store.history(sid)[-1]['text']
        assert len(store.snapshot(sid)['tickets']) == 1
        assert any(e['kind'] == 'response.rejected' and e['data'].get('category') == 'relevance' for e in store.events(sid))
    finally:
        await service.close()


async def test_verified_progress_streams_before_final_model_answer_and_can_be_interrupted(system):
    store, service = await service_with(system, [response('Invented refund completed!', [('verify_identity', {'email': 'maya@example.com', 'pin': '4242'})])])
    sid = store.create('owner', 'maya')
    stream = service.turn(sid, 'maya@example.com 4242. Check my account.', 'stream-test', 'voice')
    try:
        assert (await anext(stream))['kind'] == 'start'
        chunk = await anext(stream)
        assert chunk['data']['text'] == 'Your account is verified.\n\n'
        assert store.session(sid)['verified'] and service.client.messages.create.call_count == 0
        await stream.aclose()
        assert store.history(sid)[-1]['status'] == 'interrupted'
        assert 'Invented' not in store.history(sid)[-1]['text']
        assert not store.snapshot(sid)['refunds'] and not service.locks[sid].locked()
    finally:
        await stream.aclose()
        await service.close()
