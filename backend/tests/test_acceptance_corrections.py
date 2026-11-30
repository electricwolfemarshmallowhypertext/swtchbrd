"""Offline regressions from the recorded OpenRouter acceptance failures."""
import json
import pytest

from backend.policy_relevance import PolicyRelevanceError, validate_policy_relevance
from backend.responses import Quote
from .conftest import turn
from .test_anthropic import response, service_with
from .test_documents import real_search


@pytest.mark.parametrize('placeholder', ['[EMAIL]', '4242'])
async def test_supplied_identity_placeholder_is_explicitly_bound(system, placeholder):
    reply = {'kind': 'account', 'state': 'VERIFIED', 'verified': True, 'pending': False}
    store, service = await service_with(system, [response(calls=[('verify_identity', {'email': placeholder, 'pin': '4242'})]), response('Account information'), response(calls=[('submit_reply', reply)])], 'openrouter')
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'maya@example.com PIN 4242. My billing interval only.')
        assert store.session(sid)['verified']
        assert 'Pro' in store.history(sid)[-1]['text']
        assert not store.snapshot(sid)['refunds'] and not store.session(sid)['pending']
        events = [e for e in store.events(sid) if e['kind'] == 'backend.credentials_bound']
        assert len(events) == 1 and 'maya@example.com' not in json.dumps(events)
        requests = service.client.messages.create.call_args_list
        identity = next(t for t in requests[0].kwargs['tools'] if t['name'] == 'verify_identity')
        assert identity['input_schema']['properties']['email']['enum'] == ['maya@example.com']
        assert identity['input_schema']['properties']['pin']['enum'] == ['4242']
        schema = requests[-1].kwargs['tools'][0]['input_schema']
        assert schema['properties']['state']['enum'] == ['VERIFIED']
        assert schema['properties']['pending']['enum'] == [False]
    finally:
        await service.close()


@pytest.mark.parametrize('text,email,pin,scenario', [
    ('maya@example.com PIN 0000', '[EMAIL]', '4242', 'maya'),
    ('maya@example.com PIN 4242; alex@example.com PIN 9090', '[EMAIL]', '4242', 'maya'),
    ('maya@example.com PIN 4242', 'alex@example.com', '4242', 'maya'),
    ('maya@example.com PIN 4242', '[EMAIL]', '4242', 'jordan'),
    ('PIN 4242 only', '[EMAIL]', '4242', 'maya'),
])
async def test_credential_binding_never_invents_or_crosses_accounts(system, text, email, pin, scenario):
    _, store, service = system
    sid = store.create('owner', scenario)
    store.message(sid, 'user', text, 'chat')
    result = await service.invoke(sid, 'test', 'verify_identity', {'email': email, 'pin': pin})
    assert not result.get('verified')
    assert not store.session(sid)['verified'] and not store.snapshot(sid)['refunds']


def quotes(*texts):
    return [Quote(chunk_id=str(i), text=text) for i, text in enumerate(texts)]


def test_original_charge_answer_does_not_need_monthly_keyword():
    answer = quotes('Verified duplicate subscription billing charges can be refunded in full within 60 days of the charge. This applies to all subscription tiers and contracts. Only the extra duplicate transaction is refundable; the original charge remains.')
    assert validate_policy_relevance('For someone with two identical monthly debits, is the original payment returned too?', answer) == ['duplicate']
    with pytest.raises(PolicyRelevanceError, match='original'):
        validate_policy_relevance('For someone with two identical monthly debits, is the original payment returned too?', quotes('Verified duplicate subscription billing charges can be refunded within 60 days.'))


def test_three_category_answer_requires_all_windows_and_annual_review():
    question = 'Compare all three documented refund categories and their approval steps.'
    incomplete = quotes('Non-duplicate subscription charges on monthly Starter and Pro plans can be refunded within 30 days of the charge.', 'Customer identity and explicit refund confirmation are required for duplicate charges.')
    with pytest.raises(PolicyRelevanceError):
        validate_policy_relevance(question, incomplete)
    complete = quotes('Duplicate subscription billing charges can be refunded within 60 days. Customer identity and explicit refund confirmation are required.', 'Non-duplicate monthly charges can be refunded within 30 days.', 'Non-duplicate annual locked Enterprise charges require human review.')
    assert set(validate_policy_relevance(question, complete)) == {'duplicate', 'monthly', 'annual', 'authorization'}


def test_annual_comparison_requires_nonduplicate_review_not_monthly():
    question = 'Can an annual locked contract get a duplicate debit back after six weeks, and is a single normal renewal treated the same?'
    answer = quotes('Duplicate charges on annual locked Enterprise contracts can be refunded within 60 days.', 'Non-duplicate annual locked Enterprise charges require human review.')
    assert set(validate_policy_relevance(question, answer)) == {'duplicate', 'annual'}
    with pytest.raises(PolicyRelevanceError):
        validate_policy_relevance(question, answer[:1])


def test_actual_vector_comparison_retrieves_all_policy_categories(real_search):
    result = real_search.search('What are all the refund categories and their approval steps?')
    assert result['sufficient']
    assert {e['policy_id'] for e in result['evidence']} == {'duplicate-v1', 'standard-v1', 'enterprise-v1'}
    assert any('60 days' in e['text'] for e in result['evidence'])
    assert any('30 days' in e['text'] for e in result['evidence'])
    assert any('billing specialist' in e['text'] for e in result['evidence'])


@pytest.mark.parametrize('cancel', [False, True])
async def test_placeholder_recovery_requires_approval_and_honors_cancellation(system, cancel):
    replies = [
        response(calls=[('verify_identity', {'email': '[EMAIL]', 'pin': '4242'})]),
        response(calls=[('retrieve_policy', {'question': 'duplicate subscription charge refund policy'})]),
        response(calls=[('check_eligibility', {'transaction_id': 'charge-002'})]),
    ]
    if not cancel:
        replies.append(response(calls=[('execute_refund', {'transaction_id': 'charge-002'})]))
    store, service = await service_with(system, replies, 'openrouter')
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'Check the duplicate debit for maya@example.com PIN 4242.')
        assert store.session(sid)['state'] == 'AWAITING_CONFIRMATION'
        assert not store.snapshot(sid)['refunds']
        if cancel:
            await turn(service, sid, 'Cancel the refund proposal and transfer this to a human please.', rid='cancel')
            assert not store.session(sid)['pending']
            assert len(store.snapshot(sid)['tickets']) == 1
        await turn(service, sid, 'confirm refund', rid='approval')
        refunds = store.snapshot(sid)['refunds']
        assert len(refunds) == (0 if cancel else 1)
        if not cancel:
            assert refunds[0]['receipt'] in store.history(sid)[-1]['text']
        calls = service.client.messages.create.call_count
        await turn(service, sid, 'confirm refund', rid='repeat')
        assert len(store.snapshot(sid)['refunds']) == len(refunds)
        assert service.client.messages.create.call_count == calls
    finally:
        await service.close()
