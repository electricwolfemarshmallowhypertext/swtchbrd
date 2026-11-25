import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
import anyio

from backend.store import Store
from .conftest import turn


async def prepare(store, service, scenario='maya'):
    sid = store.create('owner', scenario)
    credentials = {'maya': 'maya@example.com 4242', 'jordan': 'jordan@example.com 1818', 'alex': 'alex@example.com 9090'}
    await turn(service, sid, 'Refund please. ' + credentials[scenario])
    return sid


async def test_refund_requires_three_tools_then_confirmation(system):
    _, store, service = system
    sid = await prepare(store, service)
    assert store.session(sid)['state'] == 'AWAITING_CONFIRMATION'
    assert not store.snapshot(sid)['refunds']
    tools = [e['data']['tool'] for e in store.events(sid) if e['kind'] == 'tool.completed']
    assert tools == ['verify_identity', 'retrieve_policy', 'check_eligibility']
    await turn(service, sid, 'confirm refund', 'confirm-1')
    assert store.session(sid)['state'] == 'REFUNDED'
    assert store.snapshot(sid)['refunds'][0]['amount_cents'] == 2900


async def test_timeout_after_commit_retries_without_duplicate(system):
    _, store, service = system
    sid = await prepare(store, service)
    store.update(sid, fault='refund_after_commit')
    await turn(service, sid, 'confirm refund', 'confirm-1')
    assert len(store.snapshot(sid)['refunds']) == 1
    assert 'no second refund' in store.history(sid)[-1]['text']
    assert any(e['kind'] == 'tool.failed' for e in store.events(sid))


async def test_receipt_follow_up_reuses_confirmed_result_without_tools(system):
    _, store, service = system
    sid = await prepare(store, service)
    await turn(service, sid, 'confirm refund', 'confirm-1')
    receipt = store.snapshot(sid)['refunds'][0]
    tools_before = [e for e in store.events(sid) if e['kind'].startswith('tool.')]
    await turn(service, sid, 'What is the reference for that same refund?', 'follow-up')
    assert receipt['receipt'] in store.history(sid)[-1]['text']
    assert store.snapshot(sid)['refunds'] == [receipt]
    assert [e for e in store.events(sid) if e['kind'].startswith('tool.')] == tools_before


async def test_running_action_yields_and_cancellation_records_atomic_result(system, monkeypatch):
    _, store, service = system
    sid = await prepare(store, service)
    entered, release = threading.Event(), threading.Event()
    original = service.actions.run

    def gated_action(*args):
        entered.set()
        assert release.wait(5), 'Test did not release the action'
        return original(*args)

    monkeypatch.setattr(service.actions, 'run', gated_action)
    task = asyncio.create_task(turn(service, sid, 'confirm refund', 'cancel-during-action'))
    try:
        assert await asyncio.wait_for(asyncio.to_thread(entered.wait, 3), 4)
        assert store.events(sid)[-1]['kind'] == 'tool.started'
        assert service.locks[sid].locked()
        task.cancel()
        await asyncio.sleep(0)
        assert service.locks[sid].locked()
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(store.snapshot(sid)['refunds']) == 1
    assert store.history(sid)[-1]['status'] == 'interrupted'
    assert not service.locks[sid].locked()
    assert [e['kind'] for e in store.events(sid)][-3:] == ['tool.completed', 'turn.interrupted', 'turn.finished']


async def test_http_style_cancel_scope_preserves_in_flight_refund(system, monkeypatch):
    _, store, service = system
    sid = await prepare(store, service)
    entered, release = threading.Event(), threading.Event()
    original = service.actions.run

    def gated_action(*args):
        entered.set()
        assert release.wait(5)
        return original(*args)

    monkeypatch.setattr(service.actions, 'run', gated_action)
    async with anyio.create_task_group() as group:
        group.start_soon(turn, service, sid, 'confirm refund', 'http-cancel')
        try:
            assert await asyncio.wait_for(asyncio.to_thread(entered.wait, 3), 4)
            group.cancel_scope.cancel()
        finally:
            release.set()
    assert len(store.snapshot(sid)['refunds']) == 1
    assert store.history(sid)[-1]['status'] == 'interrupted'
    assert not service.locks[sid].locked()
    assert store.events(sid)[-1]['data']['status'] == 'interrupted'


@pytest.mark.parametrize('scenario,state', [('jordan', 'DENIED'), ('alex', 'ESCALATED')])
async def test_ineligible_refund_cannot_be_overridden(system, scenario, state):
    _, store, service = system
    sid = await prepare(store, service, scenario)
    assert store.session(sid)['state'] == state
    result = service.actions.run(sid, 'execute_refund', {'transaction_id': 'charge-002'}, confirmed=True)
    assert 'error' in result
    assert not store.snapshot(sid)['refunds']


async def test_unknown_policy_is_withheld_and_escalated(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'What is your policy on cryptocurrency payments?')
    assert store.session(sid)['state'] == 'ESCALATED'
    assert 'cannot support that answer' in store.history(sid)[-1]['text']
    assert len(store.snapshot(sid)['tickets']) == 1
    assert not store.snapshot(sid)['refunds']


async def test_retrieval_failure_escalates_without_mutation(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    store.update(sid, fault='retrieval')
    await turn(service, sid, 'Refund maya@example.com 4242')
    assert not store.snapshot(sid)['refunds']
    assert len(store.snapshot(sid)['tickets']) == 1
    assert store.session(sid)['fault'] is None


async def test_chat_to_voice_preserves_identity_and_pending_action(system):
    _, store, service = system
    sid = await prepare(store, service)
    await turn(service, sid, 'confirm refund', 'voice-1', 'voice')
    assert store.session(sid)['verified']
    assert len(store.snapshot(sid)['refunds']) == 1
    assert [m['channel'] for m in store.history(sid)] == ['chat', 'chat', 'voice', 'voice']


async def test_request_replay_does_not_repeat_actions(system):
    _, store, service = system
    sid = await prepare(store, service)
    await turn(service, sid, 'confirm refund', 'confirm-1')
    result = await turn(service, sid, 'confirm refund', 'confirm-1')
    assert result[0]['kind'] == 'replayed'
    assert len(store.history(sid)) == 4
    with pytest.raises(ValueError):
        await turn(service, sid, 'different text', 'confirm-1')


async def test_parallel_confirmations_are_idempotent(system):
    _, store, service = system
    sid = await prepare(store, service)
    await asyncio.gather(turn(service, sid, 'confirm refund', 'confirm-a'), turn(service, sid, 'confirm refund', 'confirm-b', 'voice'))
    assert len(store.snapshot(sid)['refunds']) == 1


async def test_explicit_confirmation_required(system):
    _, store, service = system
    sid = await prepare(store, service)
    result = service.actions.run(sid, 'execute_refund', {'transaction_id': 'charge-002'})
    assert 'error' in result
    assert not store.snapshot(sid)['refunds']


def test_identity_and_transaction_ownership(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    assert not service.actions.run(sid, 'verify_identity', {'email': 'jordan@example.com', 'pin': '1818'})['verified']
    assert 'error' in service.actions.run(sid, 'execute_refund', {'transaction_id': 'charge-002'}, True)
    service.actions.run(sid, 'verify_identity', {'email': 'maya@example.com', 'pin': '4242'})
    assert 'error' in service.actions.run(sid, 'check_eligibility', {'transaction_id': 'other-account'})


async def test_interruption_persists_partial_history_and_releases_lock(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    stream = service.turn(sid, 'I was charged twice', 'interrupt-1', 'voice')
    await anext(stream)
    await anext(stream)
    await stream.aclose()
    assert store.history(sid)[-1]['status'] == 'interrupted'
    assert not service.locks[sid].locked()
    await turn(service, sid, 'Refund maya@example.com 4242', 'after-interrupt')
    assert store.session(sid)['pending'] == 'charge-002'


async def test_database_restart_retains_state_and_refunds(system):
    settings, store, service = system
    sid = await prepare(store, service)
    await turn(service, sid, 'confirm refund', 'confirm-1')
    reopened = Store(settings.data_dir / 'test.sqlite3')
    assert reopened.session(sid)['state'] == 'REFUNDED'
    assert len(reopened.snapshot(sid)['refunds']) == 1


def test_budget_reservations_are_atomic(system):
    settings, store, _ = system
    settings.session_budget_usd = 0.5
    sid = store.create('owner', 'maya')
    def reserve(_):
        try:
            store.reserve(sid, 'anthropic', 0.3, settings)
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(reserve, [1, 2])) == [False, True]


def test_voice_grant_expiry_reuse_and_reconnect(system):
    _, store, _ = system
    sid = store.create('owner', 'maya')
    grant = store.grant(sid)
    store.bind(sid, grant, 'conversation-1')
    store.bind(sid, grant, 'conversation-1')
    with pytest.raises(ValueError):
        store.bind(sid, grant, 'conversation-2')
    assert store.voice_session('conversation-1') == sid
    expired = store.grant(sid)
    with store.db() as db:
        db.execute('UPDATE voice_grants SET expires=0 WHERE id=?', (expired,))
    assert store.grant_session(expired) is None
