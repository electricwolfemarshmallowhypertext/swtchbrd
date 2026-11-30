"""Offline regressions for shared SQLite transaction admission."""
import asyncio
import threading

import pytest

from backend.store import StoreBusy


async def test_tool_and_async_writes_wait_for_same_transaction_without_blocking_reads(system):
    _, store, service = system
    sid = store.create('owner', 'maya')
    started, release = threading.Event(), threading.Event()

    def holder():
        with store.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("UPDATE sessions SET state='NEW' WHERE id=?", (sid,))
            started.set()
            assert release.wait(3)

    held = asyncio.create_task(asyncio.to_thread(holder))
    assert await asyncio.to_thread(started.wait, 1)
    tool = asyncio.create_task(asyncio.to_thread(service.actions.run, sid, 'verify_identity', {'email':'maya@example.com','pin':'4242'}))
    event = asyncio.create_task(store.acall(store.event, sid, 'test', 'test.write', {}))
    try:
        # Exceeds SQLite's 250 ms busy timeout. Both writers wait before entering SQLite.
        await asyncio.sleep(.35)
        assert not tool.done() and not event.done()
        state = await asyncio.wait_for(asyncio.to_thread(store.session, sid), .2)
        assert not state['verified']
    finally:
        release.set()
        await held
    assert (await tool)['verified']
    assert (await event)['kind'] == 'test.write'
    assert not store.snapshot(sid)['refunds']


def test_writer_wait_is_bounded_and_recovers(system):
    _, store, _ = system
    sid = store.create('owner','maya')
    store.write_wait_seconds = .05
    assert store._writer.acquire(blocking=False)
    try:
        with pytest.raises(StoreBusy):
            store.update(sid, state='VERIFIED')
    finally:
        store._writer.release()
    assert store.session(sid)['state'] == 'NEW'
    store.update(sid, state='VERIFIED')
    assert store.session(sid)['state'] == 'VERIFIED'


def test_transaction_rollback_releases_writer_slot(system):
    _, store, _ = system
    sid = store.create('owner','maya')
    with pytest.raises(ValueError):
        with store.db() as db:
            db.execute("UPDATE sessions SET verified=1 WHERE id=?", (sid,))
            raise ValueError('Abort this transaction')
    assert not store.session(sid)['verified']
    store.update(sid, verified=1)
    assert store.session(sid)['verified']


async def test_retrieval_does_not_hold_writer_slot(system, monkeypatch):
    _, store, service = system
    sid = store.create('owner','maya')
    started, release = threading.Event(), threading.Event()
    original = service.actions.rag.search

    def search(question):
        started.set()
        assert release.wait(3)
        return original(question)

    monkeypatch.setattr(service.actions.rag, 'search', search)
    retrieval = asyncio.create_task(asyncio.to_thread(service.actions.run, sid, 'retrieve_policy', {'question':'duplicate refund policy'}))
    assert await asyncio.to_thread(started.wait, 1)
    try:
        event = await asyncio.wait_for(store.acall(store.event, sid, 'test', 'during.retrieval', {}), .2)
        assert event['kind'] == 'during.retrieval'
    finally:
        release.set()
    assert (await retrieval)['sufficient']
