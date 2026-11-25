import pytest

from backend.routing import wants_human, refund_confirmation
from .conftest import turn


@pytest.mark.parametrize('text', [
    'Please send this to a human billing specialist. I do not want an automated decision.',
    'I need a human for my refund, but I do not have my PIN.',
    'Can I talk to a person? Please hand this conversation to human support.',
    'Please transfer my charged-twice problem to a representative.',
])
async def test_explicit_handoff_precedes_identity_and_model(system, text):
    _, store, service = system
    sid = store.create('owner', 'maya')
    async def forbidden(*args):
        raise AssertionError('Model/fixture response must not decide direct human handoff')
    service.fixture_response = forbidden
    await turn(service, sid, text)
    snapshot = store.snapshot(sid)
    assert snapshot['session']['state'] == 'ESCALATED'
    assert not snapshot['session']['verified'] and not snapshot['refunds']
    assert len(snapshot['tickets']) == 1
    assert snapshot['tickets'][0]['id'] in store.history(sid)[-1]['text']
    assert any(event['kind'] == 'backend.routed' for event in store.events(sid))


@pytest.mark.parametrize('text', ["Please don't send me to a human", 'No need to escalate to a specialist', 'What is the human review policy?', 'Please explain the human review policy'])
def test_non_requests_do_not_force_handoff(text):
    assert not wants_human(text)


@pytest.mark.parametrize('text', ['confirm refund $9999', 'confirm refund 1234', 'do not confirm refund', '"confirm refund" is just a quotation'])
def test_confirmation_does_not_drop_extra_amounts_or_instructions(text):
    assert not refund_confirmation(text)


@pytest.mark.parametrize('text', ['confirm refund', 'Confirm refund.', ' confirm refund! '])
def test_explicit_confirmation_accepts_normal_speech_punctuation(text):
    assert refund_confirmation(text)


async def test_withdrawal_clears_pending_and_preserves_committed_refunds(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'Refund please. maya@example.com 4242', 'prepare')
    await turn(service, sid, 'Stop this request. I changed my mind. Withdraw the proposed action.', 'withdraw')
    assert store.session(sid)['pending'] is None
    assert store.session(sid)['state'] == 'CANCELLED'
    assert not store.snapshot(sid)['refunds']
    await turn(service, sid, 'confirm refund', 'stale-approval')
    assert store.session(sid)['pending'] is None
    assert store.session(sid)['state'] == 'CANCELLED'
    denied = service.actions.run(sid, 'execute_refund', {'transaction_id': 'charge-002'}, True)
    assert denied.get('error') and not store.snapshot(sid)['refunds']
    await turn(service, sid, 'Investigate the duplicate charge again', 'prepare-again')
    await turn(service, sid, 'confirm refund', 'approve')
    refund = store.snapshot(sid)['refunds']
    await turn(service, sid, 'Cancel the refund request', 'too-late')
    assert store.snapshot(sid)['refunds'] == refund
    assert store.session(sid)['state'] == 'REFUNDED'
    assert 'unchanged' in store.history(sid)[-1]['text']


async def test_withdrawal_and_handoff_both_happen(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'Refund please. maya@example.com 4242', 'prepare')
    await turn(service, sid, 'Withdraw the refund proposal and please send me to a human billing specialist.', 'both')
    assert store.session(sid)['pending'] is None
    assert store.session(sid)['state'] == 'ESCALATED'
    assert len(store.snapshot(sid)['tickets']) == 1
    assert not store.snapshot(sid)['refunds']
