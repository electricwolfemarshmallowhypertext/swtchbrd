from uuid import NAMESPACE_DNS, uuid5

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

from .fixtures import POLICIES


class PolicySearch:
    collection = 'swtchbrd_policies_v1'

    def __init__(self, settings):
        self.settings = settings
        self.client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None) if settings.qdrant_url else QdrantClient(path=str(settings.data_dir / 'qdrant'))
        local_model = settings.data_dir / 'models' / settings.embedding_model.split('/')[-1]
        model_path = settings.embedding_model_path or (str(local_model) if (local_model / '.complete').exists() else None)
        self.encoder = TextEmbedding(model_name=settings.embedding_model, cache_dir=str(settings.data_dir / 'models'), specific_model_path=model_path, threads=2)
        vectors = list(self.encoder.embed([p['title'] + '. ' + p['text'] for p in POLICIES]))
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(self.collection, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
        self.client.upsert(self.collection, [models.PointStruct(id=str(uuid5(NAMESPACE_DNS, p['id'])), vector=v.tolist(), payload=p) for p, v in zip(POLICIES, vectors)], wait=True)

    def search(self, question: str) -> dict:
        vector = next(self.encoder.query_embed(question)).tolist()
        points = self.client.query_points(self.collection, query=vector, limit=3).points
        evidence = [{'id': p.payload['id'], 'title': p.payload['title'], 'text': p.payload['text'], 'score': round(float(p.score), 4)} for p in points]
        score = evidence[0]['score'] if evidence else 0
        return {'evidence': evidence, 'score': score, 'sufficient': score >= self.settings.rag_threshold, 'threshold': self.settings.rag_threshold, 'metric': 'cosine similarity, not a calibrated probability'}

    def close(self):
        self.client.close()
