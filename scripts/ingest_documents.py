"""Validate and index the synthetic support corpus; stop the local server first."""
import argparse
import json
from pathlib import Path

from backend.config import settings
from backend.documents import load_corpus


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, default=settings.support_docs_dir)
    parser.add_argument('--check', action='store_true', help='Validate and preview chunks without opening Qdrant or loading embeddings')
    args = parser.parse_args()
    try:
        documents, chunks = load_corpus(args.source_dir)
        if args.check:
            print(json.dumps({'documents': len(documents), 'chunks': len(chunks), 'synthetic': True, 'sources': [{'document_id': document['document_id'], 'source_path': document['source_path'], 'version': document['version'], 'chunks': sum(chunk['document_id'] == document['document_id'] for chunk in chunks)} for document in documents]}, indent=2))
            return
        from backend.rag import PolicySearch
        search = PolicySearch(settings.model_copy(update={'support_docs_dir': args.source_dir}))
        try:
            print(json.dumps(search.index_report, indent=2))
        finally:
            search.close()
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'Ingestion failed: {exc}\n')


if __name__ == '__main__':
    main()
