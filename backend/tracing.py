"""Redacted model boundary diagnostics; never alter the provider payload."""
import re
from uuid import uuid4


def redact(value, secrets=()):
    if isinstance(value, dict):
        return {key: '[REDACTED]' if key.lower() in {'pin', 'api_key', 'authorization', 'token', 'grant', 'password'} else redact(item, secrets) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, secrets) for item in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, '[REDACTED]')
        value = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[REDACTED_EMAIL]', value)
        value = re.sub(r'\b\d{4}\b', '[REDACTED_4_DIGITS]', value)
        return re.sub(r'\bsk-[A-Za-z0-9_-]+', '[REDACTED_KEY]', value)
    return value


def request_trace(service, sid, trace, model, system, messages, tools, response_schema):
    request_id = uuid4().hex
    secrets = (service.settings.openrouter_api_key, service.settings.anthropic_api_key, service.settings.elevenlabs_api_key)
    data = {'request_id': request_id, 'provider': service.provider, 'model': model,
            'phase': 'response_validation' if response_schema else 'tool_selection',
            'system': system, 'messages': messages, 'tools': tools,
            'redacted': True, 'boundary': 'Prepared provider request; credentials redacted only in this trace copy'}
    service.store.event(sid, trace, 'llm.request', redact(data, secrets))
    return request_id


def response_trace(service, sid, trace, request_id, response):
    # Deliberately exclude thinking/reasoning blocks and headers.
    content = []
    for block in response.content:
        if block.type == 'tool_use':
            content.append({'type': 'tool_use', 'name': block.name, 'input': block.input})
        elif block.type == 'text':
            content.append({'type': 'text', 'text': block.text})
    secrets = (service.settings.openrouter_api_key, service.settings.anthropic_api_key, service.settings.elevenlabs_api_key)
    service.store.event(sid, trace, 'llm.response', redact({'request_id': request_id, 'content': content,
                     'stop_reason': response.stop_reason, 'published': False,
                     'boundary': 'SDK-parsed response before backend validation; not raw HTTP evidence'}, secrets))
