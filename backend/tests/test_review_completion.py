import json
from pathlib import Path

import pytest

from backend.fixtures import CUSTOMERS
from .conftest import turn
from .test_anthropic import response, service_with
from .test_documents import real_search


async def test_recorded_claude_failure_records_real_handoff(system, real_search):
    recorded = json.loads((Path(__file__).parent / 'fixtures/claude_conflicting_age.json').read_text())
    replies = []
    for message in recorded['model_rounds']:
        if message['phase'] == 'structured_reply':
            replies.append(response(calls=[('submit_reply', json.loads(message['public_text']))]))
        else:
            replies.append(response(message['public_text'], [(c['function']['name'], c['function']['arguments']) for c in message['tool_calls']]))
    store, service = await service_with(system, replies)
    service.actions.rag = real_search
    sid = store.create('owner', 'jordan')
    try:
        await turn(service, sid, recorded['input'])
        snapshot = store.snapshot(sid)
        assert snapshot['session']['state'] == 'ESCALATED'
        assert not snapshot['session']['pending'] and not snapshot['refunds']
        assert len(snapshot['tickets']) == 1
        assert snapshot['tickets'][0]['id'] in snapshot['messages'][-1]['text']
        assert 'What looks wrong' not in snapshot['messages'][-1]['text']
        events = store.events(sid)
        assert any(e['kind'] == 'model.workflow_incomplete' for e in events)
        assert any(e['kind'] == 'backend.routed' and e['data']['tool'] == 'create_escalation' for e in events)
        assert any(e['kind'] == 'tool.completed' and e['data']['tool'] == 'create_escalation' for e in events)
        evidence = json.loads(snapshot['session']['evidence'])
        assert evidence['sufficient'] and all(item['chunk_id'] for item in evidence['evidence'])
        assert service.client.messages.create.call_count == 3
        # A follow-up approval cannot turn this unresolved review into a refund.
        await turn(service, sid, 'confirm refund', rid='stale-confirmation')
        assert not store.snapshot(sid)['refunds'] and len(store.snapshot(sid)['tickets']) == 1
        assert service.client.messages.create.call_count == 3
    finally:
        await service.close()


async def test_handoff_failure_cannot_claim_ticket_created(system, monkeypatch):
    store, service = await service_with(system, [response(calls=[('retrieve_policy', {'question': 'subscription refund policy'})]), response('Please clarify'), response(calls=[('submit_reply', {'kind': 'clarify', 'state': 'VERIFIED', 'verified': True, 'pending': False})])])
    sid = store.create('owner', 'jordan')
    service.actions.run(sid, 'verify_identity', {'email': 'jordan@example.com', 'pin': '1818'})
    run = service.actions.run
    monkeypatch.setattr(service.actions, 'run', lambda sid, name, args, confirmed=False: {'error': 'Ticket service unavailable'} if name == 'create_escalation' else run(sid, name, args, confirmed))
    try:
        await turn(service, sid, 'Please review my disputed charge.')
        assert store.history(sid)[-1]['status'] == 'error'
        assert 'handoff could not be recorded' in store.history(sid)[-1]['text']
        assert not store.snapshot(sid)['tickets'] and not store.snapshot(sid)['refunds']
        assert store.session(sid)['state'] == 'VERIFIED'
    finally:
        await service.close()


async def test_account_answer_after_current_lookup_is_not_forced_into_review(system):
    store, service = await service_with(system, [response(calls=[('retrieve_policy', {'question': 'monthly subscription policy'})]), response('Pro, monthly.'), response(calls=[('submit_reply', {'kind': 'account', 'state': 'VERIFIED', 'verified': True, 'pending': False})])])
    sid = store.create('owner', 'maya')
    service.actions.run(sid, 'verify_identity', {'email': 'maya@example.com', 'pin': '4242'})
    try:
        await turn(service, sid, 'Is my plan monthly?')
        assert store.history(sid)[-1]['text'].endswith('Your plan is Pro. Your contract is monthly.')
        assert not store.snapshot(sid)['tickets'] and not store.session(sid)['pending']
    finally:
        await service.close()


@pytest.mark.parametrize('scenario', ['maya', 'jordan', 'alex'])
async def test_abandoned_review_does_not_infer_eligibility(system, scenario):
    customer = CUSTOMERS[scenario]
    store, service = await service_with(system, [response(calls=[('retrieve_policy', {'question': 'subscription refund policy'})]), response('Please clarify'), response(calls=[('submit_reply', {'kind': 'clarify', 'state': 'VERIFIED', 'verified': True, 'pending': False})])])
    sid = store.create('owner', scenario)
    service.actions.run(sid, 'verify_identity', {'email': customer['email'], 'pin': customer['pin']})
    try:
        await turn(service, sid, 'Please review the disputed subscription charge.')
        assert store.session(sid)['state'] == 'ESCALATED'
        assert not store.session(sid)['pending'] and not store.snapshot(sid)['refunds']
        assert not any(e['kind'] == 'tool.started' and e['data']['tool'] in {'check_eligibility', 'execute_refund'} for e in store.events(sid))
    finally:
        await service.close()


@pytest.mark.parametrize('state,verified,prior_evidence', [('NEW', False, False), ('VERIFIED', True, False), ('VERIFIED', True, True), ('CANCELLED', True, True), ('DENIED', True, True)])
async def test_clarification_without_current_review_does_not_escalate(system, state, verified, prior_evidence):
    store, service = await service_with(system, [response('Please clarify'), response(calls=[('submit_reply', {'kind': 'clarify', 'state': state, 'verified': verified, 'pending': False})])])
    sid = store.create('owner', 'maya')
    store.update(sid, state=state, verified=int(verified))
    if prior_evidence:
        service.actions.run(sid, 'retrieve_policy', {'question': 'subscription refund policy'})
    try:
        await turn(service, sid, 'Something looks odd. Can you help?')
        assert store.session(sid)['state'] == state
        assert not store.snapshot(sid)['tickets']
        assert 'What looks wrong' in store.history(sid)[-1]['text']
    finally:
        await service.close()
