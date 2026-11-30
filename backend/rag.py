import re

from uuid import NAMESPACE_DNS, uuid5

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

from .documents import load_corpus


class PolicySearch:
    collection = 'swtchbrd_policy_chunks_v1'

    def __init__(self, settings, encoder=None):
        self.settings = settings
        documents, chunks = load_corpus(settings.support_docs_dir)
        self.client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None) if settings.qdrant_url else QdrantClient(path=str(settings.data_dir / 'qdrant'))
        try:
            local_model = settings.data_dir / 'models' / settings.embedding_model.split('/')[-1]
            model_path = settings.embedding_model_path or (str(local_model) if (local_model / '.complete').exists() else None)
            self.encoder = encoder or TextEmbedding(model_name=settings.embedding_model, cache_dir=str(settings.data_dir / 'models'), specific_model_path=model_path, threads=2)
            self.index_report = self._index(documents, chunks)
        except BaseException:
            self.client.close()
            raise

    def reindex(self) -> dict:
        documents, chunks = load_corpus(self.settings.support_docs_dir)
        self.index_report = self._index(documents, chunks)
        return self.index_report

    def _index(self, documents: list[dict], chunks: list[dict]) -> dict:
        existing = set()
        exists = self.client.collection_exists(self.collection)
        if exists:
            offset = None
            while True:
                points, offset = self.client.scroll(self.collection, limit=256, offset=offset, with_payload=False, with_vectors=False)
                existing.update(str(point.id) for point in points)
                if offset is None:
                    break
        desired = {str(uuid5(NAMESPACE_DNS, self.settings.embedding_model + ':' + chunk['chunk_id'])): chunk for chunk in chunks}
        additions = [(point_id, chunk) for point_id, chunk in desired.items() if point_id not in existing]
        # Validate and embed the entire replacement set before mutating the index.
        vectors = list(self.encoder.embed([chunk['title'] + '. ' + chunk['heading'] + '. ' + chunk['text'] for _, chunk in additions])) if additions else []
        if len(vectors) != len(additions):
            raise ValueError('Embedding count does not match the validated chunk count')
        if not exists:
            self.client.create_collection(self.collection, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
        if additions:
            self.client.upsert(self.collection, [models.PointStruct(id=point_id, vector=vector.tolist(), payload={**chunk, 'embedding_model': self.settings.embedding_model}) for (point_id, chunk), vector in zip(additions, vectors)], wait=True)
        stale = existing - desired.keys()
        if stale:
            self.client.delete(self.collection, points_selector=models.PointIdsList(points=sorted(stale)), wait=True)
        self.documents = {document['document_id']: document for document in documents}
        return {'collection': self.collection, 'documents': len(documents), 'chunks': len(chunks), 'upserted': len(additions), 'unchanged': len(existing & desired.keys()), 'deleted': len(stale), 'synthetic': True}

    def source(self, document_id: str, content_hash: str) -> str | None:
        document = self.documents.get(document_id)
        return document['source'] if document and document['content_hash'] == content_hash else None

    def search(self, question: str) -> dict:
        vector = next(self.encoder.query_embed(question)).tolist()
        # Comparisons need coverage across categories, not only the nearest three chunks.
        comparison = bool(re.search(r'\b(compare|comparison|all|three|3)\b|treated the same|how would.+differ', question, re.I))
        points = self.client.query_points(self.collection, query=vector, limit=8 if comparison else 3).points
        evidence = []
        for point in points:
            payload = point.payload
            evidence.append({key: payload[key] for key in ('id', 'document_id', 'policy_id', 'chunk_id', 'title', 'heading', 'text', 'version', 'synthetic', 'source_path', 'content_hash', 'start_line', 'end_line', 'start_char', 'end_char')})
            evidence[-1].update(score=round(float(point.score), 4), source_url=f"/api/knowledge/{payload['document_id']}?content_hash={payload['content_hash']}")
        score = evidence[0]['score'] if evidence else 0
        return {'evidence': evidence, 'score': score, 'sufficient': score >= self.settings.rag_threshold, 'threshold': self.settings.rag_threshold, 'metric': 'cosine similarity, not a calibrated probability'}

    def close(self):
        self.client.close()
