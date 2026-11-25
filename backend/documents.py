"""Validated synthetic Markdown sources and deterministic, source-addressable chunks."""
import hashlib
import re
import tomllib
from pathlib import Path
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field

from .fixtures import POLICIES

MAX_CHARS = 900
OVERLAP_CHARS = 120
CHUNKER_VERSION = 'sections-v1'


class Metadata(BaseModel):
    model_config = ConfigDict(extra='forbid')
    document_id: str = Field(pattern=r'^[a-z0-9][a-z0-9-]{0,79}$')
    policy_id: str
    title: str = Field(min_length=1, max_length=120)
    version: str = Field(min_length=1, max_length=80)
    synthetic: Literal[True]


def load_documents(root: Path) -> list[dict]:
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f'Support document directory does not exist: {root}')
    documents, seen = [], set()
    for path in sorted(root.rglob('*.md')):
        relative = path.relative_to(root).as_posix()
        if not path.resolve().is_relative_to(root):
            raise ValueError(f'{relative}: source must remain inside the document directory')
        try:
            source = path.read_text(encoding='utf-8')
            header = re.match(r'\A\+\+\+\n(.*?)\n\+\+\+\n', source, re.S)
            if not header:
                raise ValueError('expected +++ TOML metadata header')
            metadata = Metadata.model_validate(tomllib.loads(header[1])).model_dump()
            if metadata['policy_id'] not in {policy['id'] for policy in POLICIES}:
                raise ValueError('unknown policy_id; document cannot add authorization rules')
            if metadata['document_id'] in seen:
                raise ValueError('duplicate document_id')
            seen.add(metadata['document_id'])
            documents.append({**metadata, 'source_path': relative, 'content_hash': hashlib.sha256(source.encode()).hexdigest(), 'source': source, 'body_start': header.end()})
        except (ValueError, UnicodeError) as exc:
            raise ValueError(f'{relative}: {exc}') from exc
    if not documents:
        raise ValueError('No Markdown support documents found; refusing to replace the index with an empty corpus')
    return documents


def chunk_document(document: dict, max_chars: int = MAX_CHARS, overlap_chars: int = OVERLAP_CHARS) -> list[dict]:
    if not 0 <= overlap_chars < max_chars:
        raise ValueError('Chunk overlap must be nonnegative and smaller than chunk size')
    source = document['source']
    headings = list(re.finditer(r'^(#{1,6})\s+(.+)$', source[document['body_start']:], re.M))
    sections, stack = [], []
    position = document['body_start']
    heading = document['title']
    for match in headings:
        start = document['body_start'] + match.start()
        sections.append((position, start, heading))
        level = len(match[1])
        stack = [(depth, text) for depth, text in stack if depth < level]
        stack.append((level, match[2].strip()))
        heading = ' / '.join(text for _, text in stack)
        if len(heading) > 250:
            raise ValueError(f"{document['source_path']}: heading context exceeds 250 characters")
        position = document['body_start'] + match.end()
    sections.append((position, len(source), heading))
    chunks = []
    for section_start, section_end, heading in sections:
        words = list(re.finditer(r'\S+', source[section_start:section_end]))
        index = 0
        while index < len(words):
            last = index
            while last + 1 < len(words) and words[last + 1].end() - words[index].start() <= max_chars:
                last += 1
            if words[last].end() - words[index].start() > max_chars:
                raise ValueError(f"{document['source_path']}: a single token exceeds the chunk limit")
            start, end = section_start + words[index].start(), section_start + words[last].end()
            identity = f"{CHUNKER_VERSION}:{max_chars}:{overlap_chars}:{document['document_id']}:{document['source_path']}:{document['content_hash']}:{start}:{end}"
            chunk_id = str(uuid5(NAMESPACE_URL, identity))
            chunks.append({key: document[key] for key in ('document_id', 'policy_id', 'title', 'version', 'synthetic', 'source_path', 'content_hash')})
            chunks[-1].update(id=document['policy_id'], chunk_id=chunk_id, heading=heading, text=source[start:end], start_char=start, end_char=end, start_line=source.count('\n', 0, start) + 1, end_line=source.count('\n', 0, end) + 1, chunker=CHUNKER_VERSION)
            if last == len(words) - 1:
                break
            following = last + 1
            while following > index + 1 and words[last].end() - words[following - 1].start() <= overlap_chars:
                following -= 1
            index = following
    if not chunks:
        raise ValueError(f"{document['source_path']}: document has no body text")
    return chunks


def load_corpus(root: Path) -> tuple[list[dict], list[dict]]:
    documents = load_documents(root)
    return documents, [chunk for document in documents for chunk in chunk_document(document)]
