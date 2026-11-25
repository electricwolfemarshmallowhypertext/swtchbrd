import shutil
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.config import ROOT, Settings
from backend.documents import chunk_document, load_corpus
from backend.main import create_app
from backend.orchestrator import Orchestrator
from backend.rag import PolicySearch
from backend.store import Store
from .conftest import turn


@pytest.fixture
def corpus(tmp_path):
    directory = tmp_path / 'policies'
    shutil.copytree(ROOT / 'knowledge/policies', directory)
    return directory


class TestEncoder:
    __test__ = False
    fail = False

    def embed(self, texts):
        if self.fail:
            raise RuntimeError('Embedding unavailable')
        return iter(np.array([len(text), 1.0]) for text in texts)


def test_chunks_preserve_sources_policy_ids_and_heading_boundaries(corpus):
    documents, chunks = load_corpus(corpus)
    assert len(documents) == 3 and len(chunks) == 7
    assert len({chunk['chunk_id'] for chunk in chunks}) == len(chunks)
    for document in documents:
        parts = [chunk for chunk in chunks if chunk['document_id'] == document['document_id']]
        assert len(parts) >= 2
        assert parts == chunk_document(document)
        for chunk in parts:
            assert chunk['synthetic'] is True
            assert chunk['id'] == document['policy_id']
            assert chunk['text'] == document['source'][chunk['start_char']:chunk['end_char']]
            lines = document['source'].splitlines()
            assert chunk['text'] in '\n'.join(lines[chunk['start_line'] - 1:chunk['end_line']])
            assert len(chunk['text']) <= 900
            assert chunk['heading'] and chunk['content_hash'] == document['content_hash']


def test_long_section_windows_are_bounded_overlapping_and_lossless(corpus):
    path = corpus / 'duplicate-refunds.md'
    path.write_text(path.read_text() + '\n## Long test section\n\n' + ' '.join(f'word{i:03}' for i in range(250)), encoding='utf-8')
    documents, _ = load_corpus(corpus)
    document = next(doc for doc in documents if doc['document_id'] == 'duplicate-refunds')
    chunks = [chunk for chunk in chunk_document(document, max_chars=200, overlap_chars=40) if chunk['heading'].endswith('Long test section')]
    assert len(chunks) > 1
    assert all(len(chunk['text']) <= 200 for chunk in chunks)
    for left, right in zip(chunks, chunks[1:]):
        assert 0 < left['end_char'] - right['start_char'] <= 40
    assert set(' '.join(chunk['text'] for chunk in chunks).split()) == {f'word{i:03}' for i in range(250)}


@pytest.mark.parametrize('old,new', [('synthetic = true', 'synthetic = false'), ('duplicate-v1', 'invented-policy'), ('document_id = "duplicate-refunds"', 'document_id = "../outside"')])
def test_invalid_metadata_is_rejected_with_source_name(corpus, old, new):
    path = corpus / 'duplicate-refunds.md'
    path.write_text(path.read_text().replace(old, new), encoding='utf-8')
    with pytest.raises(ValueError, match='duplicate-refunds.md'):
        load_corpus(corpus)


def test_duplicate_ids_and_empty_corpus_are_rejected(corpus, tmp_path):
    shutil.copy(corpus / 'duplicate-refunds.md', corpus / 'duplicate-copy.md')
    with pytest.raises(ValueError, match='duplicate document_id'):
        load_corpus(corpus)
    empty = tmp_path / 'empty'
    empty.mkdir()
    with pytest.raises(ValueError, match='empty corpus'):
        load_corpus(empty)


def test_reindex_is_repeatable_and_removes_changed_deleted_sources(corpus, tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path / 'data', support_docs_dir=corpus, qdrant_url='')
    encoder = TestEncoder()
    search = PolicySearch(settings, encoder)
    try:
        assert search.index_report['upserted'] == 7
        assert search.reindex() == {**search.index_report, 'upserted': 0, 'unchanged': 7, 'deleted': 0}
        old = search.documents['duplicate-refunds']
        path = corpus / 'duplicate-refunds.md'
        path.write_text(path.read_text().replace('version = "1"', 'version = "2"'), encoding='utf-8')
        report = search.reindex()
        assert (report['upserted'], report['deleted'], report['unchanged']) == (2, 2, 5)
        assert search.source('duplicate-refunds', old['content_hash']) is None
        (corpus / 'annual-contracts.md').unlink()
        assert search.reindex()['deleted'] == 2
        points, _ = search.client.scroll(search.collection, limit=100, with_payload=True)
        assert len(points) == 5
        assert all(point.payload['document_id'] != 'annual-contracts' for point in points)
        path.write_text(path.read_text() + '\nAdditional test text.', encoding='utf-8')
        encoder.fail = True
        with pytest.raises(RuntimeError, match='Embedding unavailable'):
            search.reindex()
        assert search.client.count(search.collection).count == 5
        path.write_text('invalid metadata', encoding='utf-8')
        with pytest.raises(ValueError):
            search.reindex()
        assert search.client.count(search.collection).count == 5
    finally:
        search.close()


def test_source_endpoint_serves_only_indexed_synthetic_document_versions(corpus, tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path / 'data', support_docs_dir=corpus, qdrant_url='', enable_live_ai=False, enable_voice=False)
    search = PolicySearch(settings, TestEncoder())
    document = search.documents['duplicate-refunds']
    with TestClient(create_app(settings, search)) as client:
        response = client.get(f"/api/knowledge/duplicate-refunds?content_hash={document['content_hash']}")
        assert response.status_code == 200
        assert response.headers['content-type'].startswith('text/plain')
        assert response.text == document['source']
        assert client.get('/api/knowledge/duplicate-refunds?content_hash=old').status_code == 404
        assert client.get('/api/knowledge/not-a-document?content_hash=anything').status_code == 404


@pytest.fixture(scope='module')
def real_search(tmp_path_factory):
    model = ROOT / 'data/models/bge-small-en-v1.5'
    if not (model / '.complete').exists():
        pytest.skip('Run python -m scripts.download_model to enable the real local embedding integration test')
    settings = Settings(_env_file=None, data_dir=tmp_path_factory.mktemp('real-rag'), embedding_model_path=str(model), qdrant_url='', enable_live_ai=False, enable_voice=False)
    search = PolicySearch(settings)
    yield search
    search.close()


def test_real_bge_qdrant_retrieves_cited_chunks_and_rejects_unknown_question(real_search):
    for question, policy in [('duplicate subscription charge refund policy', 'duplicate-v1'), ('monthly Starter Pro refund within 30 days', 'standard-v1'), ('annual locked Enterprise contract human review', 'enterprise-v1')]:
        result = real_search.search(question)
        assert result['sufficient'], result
        assert policy in [evidence['id'] for evidence in result['evidence']]
        for evidence in result['evidence']:
            source = real_search.source(evidence['document_id'], evidence['content_hash'])
            assert source[evidence['start_char']:evidence['end_char']] == evidence['text']
            assert evidence['source_url'].startswith('/api/knowledge/')
    unknown = real_search.search('What is your policy on cryptocurrency payments?')
    assert not unknown['sufficient'], unknown


async def test_real_chunk_retrieval_preserves_refund_denial_and_escalation(real_search, tmp_path):
    store = Store(tmp_path / 'sessions.sqlite3')
    service = Orchestrator(store, real_search, real_search.settings)
    for scenario, credentials, expected in [('maya', 'maya@example.com 4242', 'AWAITING_CONFIRMATION'), ('jordan', 'jordan@example.com 1818', 'DENIED'), ('alex', 'alex@example.com 9090', 'ESCALATED')]:
        sid = store.create('owner', scenario)
        await turn(service, sid, 'Refund please. ' + credentials)
        assert store.session(sid)['state'] == expected
        assert not store.snapshot(sid)['refunds']
        if scenario == 'maya':
            await turn(service, sid, 'confirm refund', 'confirmed')
            assert store.snapshot(sid)['refunds'][0]['amount_cents'] == 2900
    sid = store.create('owner', 'maya')
    await turn(service, sid, 'What is your policy on cryptocurrency payments?')
    assert store.session(sid)['state'] == 'ESCALATED'
    assert not store.snapshot(sid)['refunds']
