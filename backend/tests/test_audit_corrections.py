import asyncio
import gc
import json
import sqlite3
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.concurrency import EventSlots
from backend.main import create_app
from backend.routing import supplied_identity, personal_account_request
from .conftest import FakeSearch, turn

HEADERS = {'x-swtchbrd': '1'}


async def test_contention_returns_503_without_blocking_health_and_recovers(system):
    cfg, _, _ = system
    app = create_app(cfg, FakeSearch())
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url='http://test') as client:
            lock = sqlite3.connect(cfg.data_dir / 'swtchbrd.sqlite3')
            lock.execute('BEGIN IMMEDIATE')
            task = asyncio.create_task(client.post('/api/sessions', headers=HEADERS, json={}))
            try:
                await asyncio.sleep(.03)
                assert (await asyncio.wait_for(client.get('/api/health'), .2)).status_code == 200
                assert not task.done()
                blocked = await task
                assert blocked.status_code == 503 and blocked.headers['retry-after'] == '1'
            finally:
                lock.rollback()
                lock.close()
            assert (await client.post('/api/sessions', headers=HEADERS, json={})).status_code == 200


def test_request_conflict_is_http_409_and_identical_replay_is_preserved(system):
    cfg, _, _ = system
    with TestClient(create_app(cfg, FakeSearch())) as client:
        sid = client.post('/api/sessions', headers=HEADERS, json={}).json()['session']['id']
        url = '/api/sessions/' + sid + '/chat'
        body = {'text': 'I was charged twice', 'request_id': 'audit-request'}
        assert client.post(url, headers=HEADERS, json=body).status_code == 200
        replay = client.post(url, headers=HEADERS, json=body)
        assert json.loads(replay.text)['kind'] == 'replayed'
        conflict = client.post(url, headers=HEADERS, json={**body, 'text':'Different request'})
        assert conflict.status_code == 409
        assert not client.get('/api/sessions/' + sid).json()['refunds']


async def test_midstream_database_error_is_terminal_and_next_turn_recovers(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    stream = service.turn(sid, 'Refund maya@example.com 4242', 'busy-request', 'chat')
    assert (await anext(stream))['kind'] == 'start'
    lock = sqlite3.connect(store.path)
    lock.execute('BEGIN IMMEDIATE')
    try:
        events = [event async for event in stream]
        assert events[-1] == {'kind':'done','data':{'status':'error'}}
        assert any(e['kind'] == 'error' and e['data']['retryable'] for e in events)
    finally:
        lock.rollback()
        lock.close()
        await stream.aclose()
    await turn(service, sid, 'I was charged twice', 'next-request')
    assert store.history(sid)[1]['status'] == 'interrupted'
    assert not store.snapshot(sid)['refunds']


def test_explicit_credentials_correction_and_unrelated_year():
    history = [{'role':'user','text':'I joined in 2026'}, {'role':'user','text':'maya@example.com PIN 0000'}]
    assert supplied_identity(history) == {'email':'maya@example.com','pin':'0000'}
    history.append({'role':'user','text':'Correction: maya@example.com PIN 4242'})
    assert supplied_identity(history) == {'email':'maya@example.com','pin':'4242'}
    assert personal_account_request(history[-1]['text'])
    history.append({'role':'user','text':'Correction: maya@example.com PIN 4242 or 0000'})
    assert supplied_identity(history) is None


async def test_session_lock_lifetime_keeps_waiters_serialized_and_reclaims_idle(system):
    _, store, service = system
    sid = store.create('owner','maya')
    await asyncio.gather(*(turn(service,sid,'I was charged twice',f'concurrent-{i}') for i in range(8)))
    assert len(store.history(sid)) == 16
    gc.collect()
    assert len(service.locks) == 0
    with store.db() as db:
        plan = str(db.execute('EXPLAIN QUERY PLAN SELECT * FROM messages WHERE session_id=? ORDER BY created,rowid',(sid,)).fetchall()[0]['detail'])
        assert 'messages_session_created' in plan


def test_event_stream_bounds_release_and_owner_separation():
    slots = EventSlots(3,2)
    assert slots.acquire('a') is None and slots.acquire('a') is None
    assert slots.acquire('a') == 429
    assert slots.acquire('b') is None
    assert slots.acquire('c') == 503
    slots.release('a')
    assert slots.acquire('c') is None
    slots.release('a'); slots.release('b'); slots.release('c')
    assert slots.total == 0 and not slots.owners

@pytest.mark.parametrize('bad', ['Correction: maya@example.com PIN 4242 or 0000', 'Correction: maya@example.com'])
def test_malformed_correction_can_be_replaced_by_complete_correction(bad):
    history = [{'role':'user','text':'maya@example.com PIN 0000'}, {'role':'user','text':bad}]
    assert supplied_identity(history) is None
    history.append({'role':'user','text':'Correction: maya@example.com PIN 4242'})
    assert supplied_identity(history) == {'email':'maya@example.com','pin':'4242'}


def test_session_limit_is_not_database_retry(system):
    cfg, _, _ = system
    cfg = cfg.model_copy(update={'max_turns':1})
    with TestClient(create_app(cfg, FakeSearch())) as client:
        sid = client.post('/api/sessions', headers=HEADERS, json={}).json()['session']['id']
        url = '/api/sessions/' + sid + '/chat'
        client.post(url, headers=HEADERS, json={'text':'Hello','request_id':'request-one'})
        response = client.post(url, headers=HEADERS, json={'text':'Hello again','request_id':'request-two'})
        assert response.status_code == 200 and 'retry-after' not in response.headers
        event = json.loads(response.text)
        assert event['kind'] == 'error'
        assert 'turn limit' in event['data']['message']
        assert not event['data'].get('retryable')


async def test_disconnect_while_database_locked_releases_session(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'Refund maya@example.com 4242', 'proposal')
    await turn(service, sid, 'confirm refund', 'approval')
    receipt = store.snapshot(sid)['refunds'][0]['receipt']
    stream = service.turn(sid, 'What is my receipt?', 'disconnect', 'chat')
    assert (await anext(stream))['kind'] == 'start'
    lock = sqlite3.connect(store.path)
    lock.execute('BEGIN IMMEDIATE')
    try:
        await asyncio.wait_for(stream.aclose(), 2)
        assert not service.locks[sid].locked()
    finally:
        lock.rollback()
        lock.close()
    await turn(service, sid, 'What is my receipt?', 'recover')
    snapshot = store.snapshot(sid)
    assert len(snapshot['refunds']) == 1 and snapshot['refunds'][0]['receipt'] == receipt
    assert any(m['status'] == 'interrupted' for m in snapshot['messages'])

async def test_corrected_identity_reaches_account_without_authorizing_refund(system):
    import httpx2
    from backend.responses import facts
    from .test_openrouter import wire_service, message

    def handler(request):
        body = json.loads(request.content)
        state = facts(store.snapshot(sid))
        if body.get('tool_choice'):
            reply = {'kind':'account' if state['verified'] else 'credentials',
                     'state':state['state'], 'verified':state['verified'], 'pending':state['pending']}
            return httpx2.Response(200, json=message([{'type':'tool_use','id':'reply','name':'submit_reply','input':reply}]))
        return httpx2.Response(200, json=message([{'type':'text','text':'Account verification'}]))

    store, service = await wire_service(system, handler)
    sid = store.create('owner', 'maya')
    try:
        await turn(service, sid, 'Check my account: maya@example.com PIN 0000', 'wrong-credentials')
        assert not store.session(sid)['verified']
        await turn(service, sid, 'Correction: maya@example.com PIN 4242 or 0000', 'ambiguous-correction')
        assert not store.session(sid)['verified']
        await turn(service, sid, 'Correction: maya@example.com PIN 4242', 'correct-credentials')
        assert store.session(sid)['verified']
        assert not store.session(sid)['pending'] and not store.snapshot(sid)['refunds']
        assert sum(e['kind'] == 'tool.started' and e['data']['tool'] == 'verify_identity' for e in store.events(sid)) == 2
    finally:
        await service.close()

async def test_identity_storage_contention_is_not_invalid_credentials(system, monkeypatch):
    from backend.store import StoreBusy
    _, store, service = system
    sid = store.create('owner','maya')
    def busy(*args, **kwargs):
        raise StoreBusy('Database busy')
    monkeypatch.setattr(service.actions, 'run', busy)
    events = await turn(service, sid, 'Refund maya@example.com 4242', 'busy-identity')
    assert events[-1]['data']['status'] == 'error'
    assert any(e['kind'] == 'error' and e['data']['retryable'] for e in events)
    assert not any('did not match' in e.get('data',{}).get('text','') for e in events)
    assert not store.session(sid)['verified'] and not store.snapshot(sid)['refunds']
