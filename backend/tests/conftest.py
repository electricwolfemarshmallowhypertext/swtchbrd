import pytest

from backend.config import Settings
from backend.fixtures import POLICIES
from backend.orchestrator import Orchestrator
from backend.store import Store


class FakeSearch:
    def search(self, question):
        sufficient = 'cryptocurrency' not in question.lower() and 'unknown' not in question.lower()
        return {'sufficient': sufficient, 'score': 0.88 if sufficient else 0.2, 'threshold': 0.65, 'evidence': [{**p, 'score': 0.88 if sufficient else 0.2} for p in POLICIES]}

    def close(self):
        pass


@pytest.fixture
def system(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, anthropic_api_key='', elevenlabs_api_key='')
    store = Store(tmp_path / 'test.sqlite3')
    service = Orchestrator(store, FakeSearch(), settings)
    return settings, store, service


async def turn(service, sid, text, rid='request-1', channel='chat'):
    return [event async for event in service.turn(sid, text, rid, channel)]
