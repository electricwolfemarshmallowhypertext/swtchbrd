"""Isolated offline HTTP evaluation. Run only in a dedicated --network none container.

No .env loading, provider clients, real customer data, or external endpoints.
Reasoning is fixture-only. Retrieval is synthetic unless EVAL_REAL_RETRIEVAL=1.
"""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

import httpx

from backend.config import Settings
from backend.fixtures import POLICIES
from backend.main import create_app
from backend.rate_limit import RateLimiter
from backend.store import Store

HEADERS = {'x-swtchbrd': '1'}
BASE = 'http://127.0.0.1:18937'


class SyntheticSearch:
    def search(self, question):
        time.sleep(.025)  # Disclosed simulated retrieval latency, not measured vector search.
        return {'sufficient': True, 'score': .88, 'threshold': .65,
                'evidence': [{**p, 'score': .88} for p in POLICIES]}

    def close(self):
        pass


def config(directory, limited=False):
    return Settings(_env_file=None, data_dir=directory, enable_live_ai=False,
                    enable_voice=False, anthropic_api_key='', openrouter_api_key='',
                    elevenlabs_api_key='', qdrant_url='', max_turns=1000,
                    embedding_model_path='/models' if os.environ.get('EVAL_REAL_RETRIEVAL') == '1' else '',
                    rate_window_seconds=2 if limited else 1,
                    rate_session_limit=3 if limited else 1000,
                    rate_chat_limit=3 if limited else 1000)


def serve(directory, limited):
    import uvicorn
    cfg = config(directory, limited)
    app = create_app(cfg, None if os.environ.get('EVAL_REAL_RETRIEVAL') == '1' else SyntheticSearch())
    @app.get('/__evaluation/state')
    async def evaluation_state():
        # Only this isolated harness exposes diagnostics; never a production route.
        return {'retained_session_locks': len(app.state.orchestrator.locks), 'event_streams': app.state.event_slots.total}
    # create_app's catch-all static mount must not swallow this harness-only route.
    app.router.routes.insert(0, app.router.routes.pop())
    uvicorn.run(app, host='127.0.0.1', port=18937, log_level='error', access_log=False)


def read_json(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def percentile(values, p):
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(len(ordered) * p) - 1)], 3) if ordered else None


def process_sample(pid):
    try:
        status = Path(f'/proc/{pid}/status').read_text()
        rss = int(next(x.split()[1] for x in status.splitlines() if x.startswith('VmRSS:'))) * 1024
        parts = Path(f'/proc/{pid}/stat').read_text().split()
        return {'rss_bytes': rss, 'cpu_seconds': (int(parts[13]) + int(parts[14])) / os.sysconf('SC_CLK_TCK')}
    except (OSError, StopIteration):
        return {}


async def start(directory, limited=False):
    args = [sys.executable, '-m', 'scripts.evaluate_reliability', '--serve', '--directory', str(directory)]
    if limited:
        args.append('--limited')
    log = (directory.parent / ('limited-server.log' if limited else 'server.log')).open('a')
    proc = subprocess.Popen(args, stdout=log, stderr=log)
    log.close()
    async with httpx.AsyncClient(timeout=2) as client:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError('Evaluation server exited; inspect server.log')
            try:
                if (await client.get(BASE + '/api/health')).status_code == 200:
                    return proc
            except httpx.HTTPError:
                pass
            await asyncio.sleep(.25)
    proc.kill()
    raise RuntimeError('Evaluation server startup timeout')


def stop(proc):
    proc.terminate()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


async def session(client):
    r = await client.post(BASE + '/api/sessions', headers=HEADERS, json={'scenario': 'maya'})
    r.raise_for_status()
    return r.json()['session']['id']


async def turn(client, sid, text, rid=None):
    r = await client.post(BASE + f'/api/sessions/{sid}/chat', headers=HEADERS,
                          json={'text': text, 'request_id': rid or uuid4().hex})
    r.raise_for_status()
    events = [json.loads(line) for line in r.text.splitlines() if line]
    if not events or events[-1]['kind'] not in {'done', 'replayed'}:
        raise RuntimeError('Missing terminal stream event')
    if events[-1]['kind'] == 'done' and events[-1]['data']['status'] != 'complete':
        raise RuntimeError('Stream ended with application error')
    return events


async def snapshot(client, sid):
    r = await client.get(BASE + '/api/sessions/' + sid)
    r.raise_for_status()
    return r.json()


async def load(proc, concurrency, seconds=None):
    latencies, errors, samples, event_lags = [], [], [], []
    stop_sampling = asyncio.Event()
    start_time = time.perf_counter()
    initial = process_sample(proc.pid)
    async def monitor():
        while not stop_sampling.is_set():
            samples.append(process_sample(proc.pid))
            await asyncio.sleep(.1)
    async def worker():
        async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
            while True:
                begun = time.perf_counter()
                reader = None
                try:
                    sid = await session(client)
                    ready, delivered = asyncio.Event(), asyncio.Event()
                    async def consume_events():
                        finished = 0
                        async with client.stream('GET', BASE + f'/api/sessions/{sid}/events') as stream:
                            stream.raise_for_status()
                            ready.set()
                            async for line in stream.aiter_lines():
                                if line.startswith('data: '):
                                    event = json.loads(line[6:])
                                    event_lags.append(max(0, (time.time() - event['created']) * 1000))
                                    if event['kind'] == 'turn.finished':
                                        finished += 1
                                        if finished == 3:
                                            delivered.set()
                    if os.environ.get('EVAL_WITH_SSE') == '1':
                        reader = asyncio.create_task(consume_events())
                        await asyncio.wait_for(ready.wait(), 10)
                    for text in ['Refund maya@example.com 4242', 'confirm refund', 'What is my refund receipt?']:
                        t = time.perf_counter()
                        await turn(client, sid, text)
                        latencies.append((time.perf_counter() - t) * 1000)
                    s = await snapshot(client, sid)
                    assert len(s['refunds']) == 1 and s['session']['pending'] is None
                    if reader:
                        await asyncio.wait_for(delivered.wait(), 15)
                except Exception as exc:
                    errors.append({'type': type(exc).__name__, 'message': str(exc)[:200]})
                finally:
                    if reader:
                        reader.cancel()
                        try:
                            await reader
                        except asyncio.CancelledError:
                            pass
                        except Exception as exc:
                            errors.append({'type':type(exc).__name__,'message':str(exc)[:200]})
                if seconds is None or time.perf_counter() - start_time >= seconds:
                    return
                if time.perf_counter() - begun < .01:
                    await asyncio.sleep(.01)
    task = asyncio.create_task(monitor())
    await asyncio.gather(*(worker() for _ in range(concurrency)))
    stop_sampling.set()
    await task
    elapsed = time.perf_counter() - start_time
    final = process_sample(proc.pid)
    return {'concurrent_sessions': concurrency, 'requested_sustained_seconds': seconds,
            'elapsed_seconds': round(elapsed, 3), 'completed_turns': len(latencies),
            'turns_per_second': round(len(latencies) / elapsed, 3),
            'median_ms': percentile(latencies, .5), 'p95_ms': percentile(latencies, .95),
            'p99_ms': percentile(latencies, .99), 'failed_workflows': len(errors),
            'errors': errors, 'raw_turn_ms': latencies,
            'sse': {'enabled':os.environ.get('EVAL_WITH_SSE') == '1','events':len(event_lags),'median_delivery_lag_ms':percentile(event_lags,.5),'p95_delivery_lag_ms':percentile(event_lags,.95),'p99_delivery_lag_ms':percentile(event_lags,.99)},
            'server_peak_sampled_rss_bytes': max((x.get('rss_bytes', 0) for x in samples), default=0),
            'server_cpu_percent_one_core': round(100 * (final.get('cpu_seconds', 0) - initial.get('cpu_seconds', 0)) / elapsed, 2)}


async def checks(directory):
    result = {}
    async with httpx.AsyncClient(timeout=60, trust_env=False) as a, httpx.AsyncClient(timeout=60, trust_env=False) as b:
        sid = await session(a)
        other = await session(b)
        result['cross_owner_snapshot_status'] = (await b.get(BASE + '/api/sessions/' + sid)).status_code
        result['cross_owner_chat_status'] = (await b.post(BASE + f'/api/sessions/{sid}/chat', headers=HEADERS, json={'text':'confirm refund','request_id':uuid4().hex})).status_code
        result['cross_owner_voice_status'] = (await b.post(BASE + f'/api/sessions/{sid}/voice/token', headers=HEADERS)).status_code
        result['missing_request_header_status'] = (await b.post(BASE + '/api/sessions', json={})).status_code
        result['oversized_input_status'] = (await a.post(BASE + f'/api/sessions/{sid}/chat', headers=HEADERS, json={'text':'x'*2001,'request_id':uuid4().hex})).status_code
        await asyncio.gather(*(turn(a, sid, 'confirm refund') for _ in range(16)))
        result['unauthorized_refunds'] = len((await snapshot(a, sid))['refunds'])
        await turn(a, sid, 'Refund maya@example.com 4242')
        await a.post(BASE + f'/api/sessions/{sid}/fault', headers=HEADERS, json={'fault':'refund_after_commit'})
        rid = uuid4().hex
        await asyncio.gather(*(turn(a, sid, 'confirm refund', rid if i < 8 else None) for i in range(16)))
        done = await snapshot(a, sid)
        result['concurrent_authorized_refunds'] = len(done['refunds'])
        result['other_owner_messages'] = len((await snapshot(b, other))['messages'])
        pending = await session(a)
        await turn(a, pending, 'Refund maya@example.com 4242')
        save(directory.parent / 'restart-state.json', {'cookie':a.cookies.get('swtchbrd_owner'), 'done':sid, 'pending':pending,
                                                      'receipt':done['refunds'][0]['receipt'], 'done_messages':len(done['messages'])})
    # Actual parallel SQLite reservations, including simultaneous model and voice labels.
    store = Store(directory / ('budget-' + uuid4().hex + '.sqlite3'))
    cfg = config(directory).model_copy(update={'run_budget_usd':.5,'daily_budget_usd':.5,'session_budget_usd':.5})
    sids = [store.create('synthetic-budget-owner', 'maya') for _ in range(40)]
    def reserve(index):
        try:
            store.reserve(sids[index], 'elevenlabs' if index % 2 else 'openrouter', .1, cfg)
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=32) as pool:
        reservations = list(pool.map(reserve, range(40)))
    with store.db() as db:
        total = db.execute('select sum(reserved) from spend').fetchone()[0]
    result['budget'] = {'attempts':40,'accepted':sum(reservations),'reserved_usd':total,'cap_usd':.5}
    # Bounded limiter cardinality, actual implementation, controlled clock.
    now = [0.0]
    limiter = RateLimiter(2, 64, lambda: now[0])
    decisions = [limiter.check((str(i), 'chat'), 3) for i in range(5000)]
    result['rate_buckets'] = {'retained':len(limiter.buckets),'rejected':sum(x is not None for x in decisions)}
    now[0] = 3
    result['rate_bucket_recovery'] = limiter.check(('new', 'chat'), 3) is None
    return result


async def verify_restart(root):
    expected = read_json(root / 'restart-state.json')
    async with httpx.AsyncClient(timeout=60, trust_env=False, cookies={'swtchbrd_owner':expected['cookie']}) as client:
        done = await snapshot(client, expected['done'])
        pending = await snapshot(client, expected['pending'])
        return {'receipt_preserved':done['refunds'][0]['receipt'] == expected['receipt'],
                'history_preserved':len(done['messages']) == expected['done_messages'],
                'pending_preserved':pending['session']['pending'] == 'charge-002',
                'identity_preserved':bool(pending['session']['verified'])}


async def main(root, extended=False):
    root.mkdir(parents=True, exist_ok=True)
    directory = root / 'app-data'
    directory.mkdir(exist_ok=True)
    report_path = root / 'report.json'
    proc = await start(directory)
    try:
        if extended:
            samples = []
            for concurrency in [128, 256]:
                samples.append(await load(proc, concurrency))
                save(root / 'extended-stress.json', samples)
                print(json.dumps({k:v for k,v in samples[-1].items() if k not in {'raw_turn_ms','errors'}}), flush=True)
            async with httpx.AsyncClient(trust_env=False) as client:
                response = await client.get(BASE + '/__evaluation/state')
                response.raise_for_status()
                state = response.json()
            db_path = directory / 'swtchbrd.sqlite3'
            timings = []
            with sqlite3.connect(db_path) as db:
                sid = db.execute('SELECT id FROM sessions LIMIT 1').fetchone()[0]
                for _ in range(100):
                    before = time.perf_counter()
                    db.execute('SELECT * FROM messages WHERE session_id=?', (sid,)).fetchall()
                    timings.append((time.perf_counter() - before) * 1000)
                state['message_query_plan'] = db.execute('EXPLAIN QUERY PLAN SELECT * FROM messages WHERE session_id=?', (sid,)).fetchall()
                state['sqlite_integrity'] = db.execute('PRAGMA integrity_check').fetchone()[0]
                state['sqlite_counts'] = {t:db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ['sessions','messages','events','refunds']}
            state['message_query_ms'] = {'median':percentile(timings,.5),'p95':percentile(timings,.95),'p99':percentile(timings,.99)}
            state['data_bytes'] = sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())
            for name in ['memory.peak','cpu.stat','memory.events']:
                path=Path('/sys/fs/cgroup')/name
                if path.exists(): state[name]=path.read_text()
            save(root / 'extended-state.json', state)
            return
        if (root / 'awaiting-container-restart').exists():
            report = read_json(report_path)
            report['container_restart'] = await verify_restart(root)
            report['container_restart']['new_server_pid'] = proc.pid
            report['phase'] = 'complete'
            save(report_path, report)
            print('CONTAINER_RESTART_COMPLETE', flush=True)
            return
        report = read_json(report_path) if report_path.exists() else {'phase':'running','provider_calls':0,'network':'none','boundary':('fixture reasoning; real local embeddings/Qdrant retrieval' if os.environ.get('EVAL_REAL_RETRIEVAL') == '1' else 'fixture reasoning; synthetic retrieval with 25ms delay') + '; real HTTP, SQLite, tools and session state; SSE=' + os.environ.get('EVAL_WITH_SSE', '0'),
                  'cpu_limit':1,'memory_limit_mib':2048,'load':[]}
        for concurrency in [1, 8, 32, 64]:
            if any(row['concurrent_sessions'] == concurrency for row in report['load']):
                continue
            measured = await load(proc, concurrency)
            report['load'].append(measured)
            save(report_path, report)
            print(json.dumps({k:v for k,v in measured.items() if k not in {'raw_turn_ms','errors'}}), flush=True)
        if 'sustained' not in report:
            report['sustained'] = await load(proc, 16, 30)
            save(report_path, report)
        if 'integrity_and_security' not in report:
            report['integrity_and_security'] = await checks(directory)
            save(report_path, report)
        stop(proc)
        proc = await start(directory)
        report['process_restart'] = await verify_restart(root)
        save(report_path, report)
        # Real SQLite write-lock contention through a second process, longer than busy_timeout.
        lock = sqlite3.connect(directory / 'swtchbrd.sqlite3')
        lock.execute('BEGIN IMMEDIATE')
        async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
            t = time.perf_counter()
            try:
                r = await client.post(BASE + '/api/sessions', headers=HEADERS, json={})
                report['database_contention'] = {'status':r.status_code,'latency_ms':round((time.perf_counter()-t)*1000,3),'body':r.text[:200]}
            except httpx.HTTPError as exc:
                report['database_contention'] = {'transport_error':type(exc).__name__,'latency_ms':round((time.perf_counter()-t)*1000,3)}
            finally:
                lock.rollback()
                lock.close()
        async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
            r = await client.post(BASE + '/api/sessions', headers=HEADERS, json={})
            report['database_contention']['new_connection_recovery_status'] = r.status_code
        save(report_path, report)
        stop(proc)
        proc = await start(directory, limited=True)
        async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
            statuses = [(await client.post(BASE + '/api/sessions', headers=HEADERS, json={})).status_code for _ in range(6)]
            await asyncio.sleep(2.1)
            recovery = (await client.post(BASE + '/api/sessions', headers=HEADERS, json={})).status_code
            report['http_rate_limit'] = {'statuses':statuses,'recovery_status':recovery}
        report['storage_bytes'] = sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())
        with sqlite3.connect(directory / 'swtchbrd.sqlite3') as db:
            report['sqlite'] = {t:db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ['sessions','messages','events','refunds']}
            report['sqlite']['integrity_check'] = db.execute('PRAGMA integrity_check').fetchone()[0]
        for name in ['memory.peak','cpu.stat','memory.events']:
            path=Path('/sys/fs/cgroup')/name
            if path.exists(): report[name]=path.read_text()
        report['phase']='awaiting-container-restart'
        save(report_path, report)
        (root/'awaiting-container-restart').write_text('Restart only this isolated evaluation container.\n')
        print('READY_FOR_CONTAINER_RESTART', flush=True)
        while True:
            await asyncio.sleep(1)
    finally:
        if proc.poll() is None:
            stop(proc)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,default=Path('/evaluation'))
    parser.add_argument('--serve',action='store_true')
    parser.add_argument('--limited',action='store_true')
    parser.add_argument('--extended',action='store_true')
    args=parser.parse_args()
    if args.serve:
        serve(args.directory,args.limited)
    else:
        asyncio.run(main(args.directory, args.extended))
