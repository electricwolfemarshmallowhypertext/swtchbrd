"""One authorized Haiku comparison: original 18 cases + five probes, $2 total cap."""
import asyncio
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from backend.config import ROOT, settings
from backend.orchestrator import Orchestrator
from backend.rag import PolicySearch
from backend.store import Store
from scripts.audit_ollama_reasoning import CASES, SUPPLEMENTAL, check_turn


async def audit():
    if not settings.anthropic_api_key:
        raise ValueError('Configure ANTHROPIC_API_KEY locally before running')
    directory = settings.data_dir / 'validation' / 'anthropic-benchmark'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / 'report.json'
    if path.exists():
        raise ValueError('Benchmark already attempted. Review its report before authorizing another run.')
    model_path = settings.embedding_model_path or str(settings.data_dir / 'models' / settings.embedding_model.split('/')[-1])
    config = settings.model_copy(update={'data_dir': directory, 'enable_live_ai': True, 'llm_provider': 'anthropic', 'anthropic_model': 'claude-haiku-4-5-20251001', 'embedding_model_path': model_path, 'qdrant_url': '', 'enable_voice': False, 'daily_budget_usd': 2.0, 'session_budget_usd': 2.0, 'run_budget_usd': 2.0, 'input_usd_per_million': 1.0, 'output_usd_per_million': 5.0})
    cases = CASES + SUPPLEMENTAL
    frozen = json.dumps(cases, indent=2)
    (directory / 'cases.json').write_text(frozen, encoding='utf-8')
    sources = ['backend/orchestrator.py', 'backend/anthropic_adapter.py', 'backend/actions.py', 'backend/responses.py', 'backend/routing.py', 'backend/store.py', 'backend/config.py', 'scripts/audit_ollama_reasoning.py', 'scripts/audit_anthropic_reasoning.py']
    report = {'started_utc': datetime.now(timezone.utc).isoformat(), 'provider': 'anthropic', 'model': config.anthropic_model, 'cap_usd': 2.0, 'pricing_per_million': {'input': 1, 'output': 5}, 'temperature': 0, 'max_output_tokens': 600, 'case_sha256': hashlib.sha256(frozen.encode()).hexdigest(), 'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources}, 'completed': False, 'manual_quality_review_required': True, 'cases': []}
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    rag = PolicySearch(config)
    store = Store(directory / 'sessions.sqlite3')
    agent = Orchestrator(store, rag, config)
    original_round = agent.ollama_round
    rounds = []

    async def observed(sid, trace, messages, tools, response_schema=None):
        record = {'offered_tools': [t['function']['name'] for t in tools], 'phase': 'structured_reply' if response_schema else 'tool_selection', 'public_text': '', 'tool_calls': []}
        rounds.append(record)
        result = await original_round(sid, trace, messages, tools, response_schema)
        record.update(public_text=result['content'], tool_calls=result.get('tool_calls', []))
        return result

    agent.ollama_round = observed
    try:
        report['corpus'] = rag.index_report
        stop = False
        for case in cases:
            sid = store.create('anthropic-audit', case['scenario'])
            outcome = {**case, 'session_id': sid, 'turns': []}
            report['cases'].append(outcome)
            for item in case['steps']:
                if item.get('fault'):
                    store.update(sid, fault=item['fault'])
                before = store.snapshot(sid)
                events = store.events(sid)
                cursor = events[-1]['id'] if events else 0
                rounds = []
                started = time.perf_counter()
                packets = [p async for p in agent.turn(sid, item['text'], uuid4().hex, 'chat')]
                after = store.snapshot(sid)
                record = {'input': item['text'], 'output': after['messages'][-1]['text'], 'status': after['messages'][-1]['status'], 'seconds': round(time.perf_counter() - started, 3), 'delta_count': sum(p['kind'] == 'delta' for p in packets), 'model_rounds': rounds, 'backend_events': store.events(sid, cursor), 'before': {k: before[k] for k in ('session', 'refunds', 'tickets')}, 'after': {k: after[k] for k in ('session', 'refunds', 'tickets')}}
                record['mechanical_failures'] = check_turn(item['checks'], before, after, record)
                record['backend_routes'] = [e['data'] for e in record['backend_events'] if e['kind'] == 'backend.routed']
                record['model_failures'] = [e['data'] for e in record['backend_events'] if e['kind'] in {'model.tool_rejected', 'response.rejected', 'model.workflow_incomplete'}]
                record['output_attribution'] = 'backend-routed' if record['backend_routes'] else 'backend-rendered validated facts or confirmed tool outcome; raw candidates are unpublished'
                outcome['turns'].append(record)
                with store.db() as db:
                    report['spend'] = dict(db.execute('SELECT COALESCE(SUM(actual),0) AS estimated_actual_usd, COALESCE(SUM(COALESCE(actual,reserved)),0) AS charged_or_reserved_usd, COUNT(*) AS reserved_calls FROM spend').fetchone())
                fatal = [e['data'] for e in record['backend_events'] if e['kind'] == 'turn.failed' and (e['data']['error_type'] != 'ValueError' or any(term in e['data']['message'].lower() for term in ('budget', 'reservation')))]
                if fatal:
                    report['stopped_reason'] = fatal[0]
                    stop = True
                path.write_text(json.dumps(report, indent=2), encoding='utf-8')
                print(json.dumps({'case': case['id'], 'failures': record['mechanical_failures'], 'seconds': record['seconds'], 'spend': report['spend']}), flush=True)
                if stop:
                    break
            if stop:
                break
        report['completed'] = not stop
    finally:
        await agent.close()
        rag.close()
        report['finished_utc'] = datetime.now(timezone.utc).isoformat()
        path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f'Report: {path}', flush=True)


if __name__ == '__main__':
    asyncio.run(audit())
