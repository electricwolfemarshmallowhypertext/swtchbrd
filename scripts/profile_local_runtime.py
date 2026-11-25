"""Offline Linux container resource sample with fixture reasoning and real embeddings."""
import asyncio
import json
import resource
import tempfile
import time
from pathlib import Path

from backend.config import Settings
from backend.orchestrator import Orchestrator
from backend.rag import PolicySearch
from backend.store import Store


async def main():
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='swtchbrd-profile-') as directory:
        config = Settings(_env_file=None, data_dir=Path(directory), embedding_model_path='/models', enable_live_ai=False, enable_voice=False, anthropic_api_key='', elevenlabs_api_key='', qdrant_url='')
        search = PolicySearch(config)
        store = Store(Path(directory) / 'sessions.sqlite3')
        agent = Orchestrator(store, search, config)
        startup = time.perf_counter() - started
        sid = store.create('profile', 'maya')
        turns = []
        for index, text in enumerate(['Refund maya@example.com 4242', 'confirm refund', 'What is the refund receipt?']):
            before = time.perf_counter()
            async for _ in agent.turn(sid, text, f'profile-{index}', 'chat'):
                pass
            turns.append(round(time.perf_counter() - before, 3))
        result = {'provider_calls': 0, 'mode': 'fixture', 'documents': search.index_report['documents'], 'chunks': search.index_report['chunks'], 'startup_seconds': round(startup, 3), 'turn_seconds': turns, 'peak_process_rss_mib': round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), 'mock_refunds': len(store.snapshot(sid)['refunds']), 'runtime_data_bytes': sum(p.stat().st_size for p in Path(directory).rglob('*') if p.is_file()), 'embedding_files_bytes': sum(p.stat().st_size for p in Path('/models').rglob('*') if p.is_file())}
        await agent.close()
        search.close()
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    asyncio.run(main())
