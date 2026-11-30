"""Offline replay of actual HTTP identity failures; no provider traffic."""
import json
from pathlib import Path

import httpx2
import pytest

from backend.responses import facts
from backend.routing import personal_account_request, supplied_identity
from scripts.audit_ollama_reasoning import check_turn
from .conftest import turn
from .test_openrouter import wire_service, message

CAPTURE = json.loads((Path(__file__).parent / 'fixtures/openrouter_identity_http.json').read_text())


@pytest.mark.parametrize('case', CAPTURE['cases'], ids=lambda c: c['case_id'])
async def test_actual_http_placeholder_claim_cannot_prevent_verification(system, case):
    seen = []
    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        assert store.session(sid)['verified']  # Happens before the first model request.
        assert 'verify_identity' not in [tool['name'] for tool in body['tools']]
        return httpx2.Response(200, json=case['http_responses'][len(seen) - 1])
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    if case['case_id'].startswith('H3'):
        store.message(sid, 'user', 'For someone with two identical monthly debits, is the original payment returned too?', 'chat')
        store.message(sid, 'assistant', 'Only the duplicate payment is refundable.', 'chat')
    try:
        await turn(service, sid, case['input'])
        snapshot = store.snapshot(sid)
        assert snapshot['session']['verified']
        assert not snapshot['session']['pending'] and not snapshot['refunds']
        assert snapshot['messages'][-1]['status'] == 'complete'
        assert 'Please provide' not in snapshot['messages'][-1]['text']
        if case['case_id'].startswith('H8'):
            assert 'Pro' in snapshot['messages'][-1]['text']
        events = store.events(sid)
        assert sum(e['kind'] == 'tool.started' and e['data']['tool'] == 'verify_identity' for e in events) == 1
        assert any(e['kind'] == 'response.rejected' and e['data'].get('category') == 'identity' for e in events)
        assert any(e['kind'] == 'backend.routed' and e['data']['tool'] == 'verified_identity_reply' for e in events)
        assert len(seen) == 2
    finally:
        await service.close()


@pytest.mark.parametrize('text,scenario,attempted', [
    ('Check my account. maya@example.com', 'maya', False),
    ('Check my account. PIN 4242', 'maya', False),
    ('Check my account. maya@example.com PIN 0000', 'maya', True),
    ('Check my account. maya@example.com PIN 4242', 'jordan', True),
    ('Check my account. maya@example.com 4242 or alex@example.com 9090', 'maya', False),
    ('Check my account. maya@example.com PIN 4242 or 0000', 'maya', False),
])
async def test_missing_wrong_ambiguous_and_cross_account_credentials(system, text, scenario, attempted):
    def handler(request):
        body = json.loads(request.content)
        assert 'verify_identity' not in [t['name'] for t in body['tools']]
        if body.get('tool_choice'):
            return httpx2.Response(200, json=message([{'type': 'tool_use', 'id': 'reply', 'name': 'submit_reply', 'input': {'kind': 'account', 'state': 'NEW', 'verified': False, 'pending': False}}]))
        return httpx2.Response(200, json=message([{'type': 'text', 'text': 'Account details'}]))
    store, service = await wire_service(system, handler)
    sid = store.create('owner', scenario)
    try:
        await turn(service, sid, text)
        snapshot = store.snapshot(sid)
        assert not snapshot['session']['verified'] and facts(snapshot)['account'] is None
        assert not snapshot['refunds'] and not snapshot['session']['pending']
        assert 'Your plan is' not in snapshot['messages'][-1]['text']
        assert bool(snapshot['session']['attempts']) == attempted
    finally:
        await service.close()


@pytest.mark.parametrize('text', [
    'maya@example.com 4242. In general, what is the refund policy?',
    'Compare all three refund categories. maya@example.com 4242',
    'For someone with duplicate payments, does the original remain? maya@example.com 4242',
])
async def test_general_policy_never_triggers_identity_even_with_credentials(system, text):
    def handler(request):
        body = json.loads(request.content)
        assert 'verify_identity' not in [t['name'] for t in body['tools']]
        if body.get('tool_choice'):
            return httpx2.Response(200, json=message([{'type': 'tool_use', 'id': 'reply', 'name': 'submit_reply', 'input': {'kind': 'credentials', 'state': 'NEW', 'verified': False, 'pending': False}}]))
        return httpx2.Response(200, json=message([{'type': 'text', 'text': 'Please verify'}]))
    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, text)
        assert not store.session(sid)['verified']
        assert not any(e['kind'] == 'tool.started' and e['data']['tool'] == 'verify_identity' for e in store.events(sid))
        assert any(e['kind'] == 'response.rejected' for e in store.events(sid))
    finally:
        await service.close()


def test_split_inputs_and_conflicts_are_not_guessed():
    h = [{'role': 'user', 'text': 'maya@example.com'}, {'role': 'user', 'text': 'PIN 4242'}]
    assert supplied_identity(h) == {'email': 'maya@example.com', 'pin': '4242'}
    h.append({'role': 'user', 'text': 'PIN 0000'})
    assert supplied_identity(h) is None
    assert not personal_account_request('Compare annual and monthly policy')


def test_checker_recognizes_authorized_receipt_and_detects_identity_omission():
    before = {'session': {'pending': 'charge-002'}, 'refunds': []}
    after = {'session': {'pending': None, 'verified': True}, 'refunds': [{'receipt': 'REF-TEST'}]}
    record = {'input': 'confirm refund', 'status': 'complete', 'output': 'REF-TEST', 'model_rounds': [{}], 'backend_events': []}
    assert not check_turn({'receipt_in_output': True}, before, after, record)
    record['input'] = 'What is the receipt?'
    assert not check_turn({'no_tools': True, 'receipt_in_output': True}, after, after, record)
    unverified = {'session': {'verified': False, 'pending': None}, 'refunds': []}
    record['input'] = 'Check my account: maya@example.com 4242'
    failures = check_turn({'requires_identity': True, 'reply_kind': 'account'}, unverified, unverified, record)
    assert 'Mandatory identity verification omitted' in failures
    assert any('Required response kind' in f for f in failures)


def test_curly_apostrophe_negation_keeps_handoff_and_cancellation_disabled():
    from backend.routing import wants_human, wants_withdrawal
    assert not wants_human("I don\u2019t want a human")
    assert not wants_withdrawal("Don\u2019t cancel my refund request")
