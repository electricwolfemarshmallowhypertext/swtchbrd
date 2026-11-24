"""Download the official Qdrant ONNX model with requests when Hub streaming is unavailable."""
import hashlib
import json

import requests

from backend.config import settings

REPO = 'Qdrant/bge-small-en-v1.5-onnx-Q'
FILES = ['config.json', 'special_tokens_map.json', 'tokenizer.json', 'tokenizer_config.json', 'model_optimized.onnx']


def main():
    if settings.embedding_model != 'BAAI/bge-small-en-v1.5':
        raise SystemExit('This download helper supports the default BGE model only.')
    target = settings.data_dir / 'models' / 'bge-small-en-v1.5'
    target.mkdir(parents=True, exist_ok=True)
    with requests.Session() as client:
        metadata = client.get(f'https://huggingface.co/api/models/{REPO}', timeout=30)
        metadata.raise_for_status()
        revision = metadata.json()['sha']
        tree = client.get(f'https://huggingface.co/api/models/{REPO}/tree/{revision}', timeout=30)
        tree.raise_for_status()
        hashes = {entry['path']: entry.get('lfs', {}).get('oid') for entry in tree.json()}
        for name in FILES:
            path = target / name
            expected = hashes.get(name)
            if path.exists() and expected and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
                continue
            with client.get(f'https://huggingface.co/{REPO}/resolve/{revision}/{name}', stream=True, timeout=(30, 120)) as response:
                response.raise_for_status()
                digest = hashlib.sha256()
                temporary = path.with_suffix(path.suffix + '.part')
                with temporary.open('wb') as output:
                    for chunk in response.iter_content(1024 * 1024):
                        output.write(chunk)
                        digest.update(chunk)
                if expected and digest.hexdigest() != expected:
                    raise RuntimeError(f'Model checksum failed: {name}')
                temporary.replace(path)
            print(f'Downloaded {name}', flush=True)
    (target / '.complete').write_text(json.dumps({'repo': REPO, 'revision': revision}), encoding='utf-8')
    print(f'Model ready: {target}')


if __name__ == '__main__':
    main()
