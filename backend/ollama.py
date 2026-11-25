"""Local Ollama streaming protocol. Tool execution stays in the orchestrator."""
import json
from urllib.parse import urlsplit

import httpx


class Ollama:
    def __init__(self, settings, transport=None):
        address = urlsplit(settings.ollama_url)
        if address.scheme != 'http' or address.hostname not in {'127.0.0.1', 'localhost', '::1', 'host.docker.internal'} or address.username or address.password or address.query or address.fragment or address.path not in {'', '/'}:
            raise ValueError('Ollama must use a local HTTP endpoint')
        self.settings = settings
        self.http = httpx.AsyncClient(base_url=settings.ollama_url.rstrip('/'), timeout=httpx.Timeout(settings.ollama_timeout_seconds, connect=5), trust_env=False, transport=transport)

    async def stream(self, messages, tools, response_schema=None):
        body = {'model': self.settings.ollama_model, 'messages': messages, 'tools': tools, 'stream': True, 'think': False, 'keep_alive': '5m', 'options': {'temperature': 0, 'num_predict': 600, 'num_ctx': self.settings.ollama_num_ctx}}
        if response_schema is not None:
            body['format'] = response_schema
        message = {'role': 'assistant', 'content': ''}
        calls = []
        finished = False
        async with self.http.stream('POST', '/api/chat', json=body) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                packet = json.loads(line)
                if packet.get('error'):
                    raise RuntimeError('Ollama returned an error')
                part = packet.get('message', {})
                # Thinking is private protocol context, never emitted to chat or traces.
                if part.get('thinking'):
                    message['thinking'] = message.get('thinking', '') + part['thinking']
                if part.get('content'):
                    message['content'] += part['content']
                    yield {'kind': 'text', 'text': part['content']}
                calls.extend(part.get('tool_calls') or [])
                if len(calls) > 8 or len(json.dumps(message)) > 50000:
                    raise ValueError('Local model response limit reached')
                if packet.get('done'):
                    if packet.get('done_reason') == 'length':
                        raise ValueError('Local model output limit reached; retry with a shorter request')
                    if calls:
                        message['tool_calls'] = calls
                    yield {'kind': 'done', 'message': message, 'usage': {key: packet[key] for key in ('prompt_eval_count', 'eval_count', 'total_duration', 'load_duration', 'prompt_eval_duration', 'eval_duration') if key in packet}}
                    finished = True
                    break
        if not finished:
            raise RuntimeError('Ollama stream ended without a final result')

    async def close(self):
        await self.http.aclose()
