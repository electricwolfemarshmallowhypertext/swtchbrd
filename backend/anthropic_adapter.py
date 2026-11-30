"""Claude transport for the shared, backend-validated reasoning workflow."""
import json
import time

from .tracing import request_trace, response_trace


def request_messages(messages):
    system, converted, pending = [], [], []
    for message in messages:
        role = message['role']
        if role == 'system':
            system.append(message['content'])
            continue
        if role == 'tool':
            if not pending or pending[0]['name'] != message['tool_name']:
                raise ValueError('Tool response does not match its model invocation')
            call = pending.pop(0)
            block = {'type': 'tool_result', 'tool_use_id': call['id'], 'content': message['content'], 'is_error': bool(json.loads(message['content']).get('error'))}
            if converted and converted[-1]['role'] == 'user' and isinstance(converted[-1]['content'], list):
                converted[-1]['content'].append(block)
            else:
                converted.append({'role': 'user', 'content': [block]})
            continue
        content = []
        if message.get('content'):
            content.append({'type': 'text', 'text': message['content']})
        for call in message.get('tool_calls', []):
            function = call['function']
            block = {'type': 'tool_use', 'id': call['id'], 'name': function['name'], 'input': function['arguments']}
            content.append(block)
            pending.append(block)
        if content:
            converted.append({'role': role, 'content': content})
    if pending:
        raise ValueError('Missing tool response')
    return '\n\n'.join(system), converted


async def anthropic_round(service, sid, trace, messages, tools, response_schema=None):
    config = service.settings
    provider = service.provider
    model = config.openrouter_model if provider == 'openrouter' else config.anthropic_model
    system, converted = request_messages(messages)
    offered = [{'name': t['function']['name'], 'description': t['function']['description'], 'input_schema': t['function']['parameters']} for t in tools]
    # SDK 2.x removed the typed sampling argument; Haiku 4.5 still accepts it on the wire.
    request = {'model': model, 'max_tokens': 600, 'extra_body': {'temperature': 0}, 'extra_headers': {'anthropic-version': '2023-06-01'}, 'system': system, 'messages': converted}
    if provider == 'openrouter':
        request['extra_body']['provider'] = {
            'allow_fallbacks': False, 'require_parameters': True,
            'max_price': {'prompt': config.input_usd_per_million, 'completion': config.output_usd_per_million},
        }
    if response_schema:
        offered = [{'name': 'submit_reply', 'description': 'Return the selected response for backend validation; this performs no business action.', 'input_schema': response_schema}]
        request['tool_choice'] = {'type': 'tool', 'name': 'submit_reply'}
    if offered:
        request['tools'] = offered
    # Reserve a deliberately conservative UTF-8 bound plus protocol overhead.
    input_bound = len(json.dumps(request, ensure_ascii=False).encode()) + 4096
    if input_bound > 50000:
        raise ValueError('Conversation context limit reached')
    # OpenRouter can report cache writes separately; allow the maximum 2x input cache-write rate.
    input_multiplier = 2 if provider == 'openrouter' else 1
    reserve = (input_bound * input_multiplier * config.input_usd_per_million + 600 * config.output_usd_per_million) / 1_000_000
    budget_id = (await service.store.acall(service.store.reserve, sid, provider, reserve, config))
    request_id = await service.store.acall(request_trace, service, sid, trace, model, system, converted, offered, response_schema)
    started = time.perf_counter()
    # No retries. Interrupted/failed requests retain their full reservation.
    response = await service.client.messages.create(**request)
    await service.store.acall(response_trace, service, sid, trace, request_id, response)
    usage = response.usage
    cache_read = (getattr(usage, 'cache_read_input_tokens', 0) or 0) if provider == 'openrouter' else 0
    cache_write = (getattr(usage, 'cache_creation_input_tokens', 0) or 0) if provider == 'openrouter' else 0
    if any(type(value) is not int or value < 0 for value in (usage.input_tokens, usage.output_tokens, cache_read, cache_write)):
        raise ValueError('Provider returned invalid usage; reservation retained')
    input_tokens = usage.input_tokens + cache_read + cache_write
    # Conservative estimate, not a provider invoice: cache reads use the input ceiling,
    # and cache writes use the highest published Haiku cache-write multiplier.
    cost = ((usage.input_tokens + cache_read + 2 * cache_write) * config.input_usd_per_million + usage.output_tokens * config.output_usd_per_million) / 1_000_000
    (await service.store.acall(service.store.settle, budget_id, cost))
    (await service.store.acall(service.store.event, sid, trace, 'llm.usage', {'provider': provider, 'model': model, 'phase': 'response_validation' if response_schema else 'tool_selection', 'input_tokens': input_tokens, 'cache_read_input_tokens': cache_read, 'cache_creation_input_tokens': cache_write, 'output_tokens': usage.output_tokens, 'estimated_cost_usd': cost, 'reserved_usd': reserve, 'latency_ms': round((time.perf_counter() - started) * 1000, 1), 'stop_reason': response.stop_reason}))
    calls = [b for b in response.content if b.type == 'tool_use']
    text = ''.join(b.text for b in response.content if b.type == 'text')
    if response_schema:
        text = json.dumps(calls[0].input) if len(calls) == 1 and calls[0].name == 'submit_reply' else ''
    message = {'role': 'assistant', 'content': text, 'tool_calls': [] if response_schema else [{'id': c.id, 'function': {'name': c.name, 'arguments': c.input}} for c in calls]}
    (await service.store.acall(service.store.event, sid, trace, 'model.candidate', {'phase': 'structured_reply' if response_schema else 'tool_selection', 'text': text, 'tools': [c.name for c in calls], 'published': False}))
    if cost > reserve:
        raise ValueError('Provider usage exceeded its conservative reservation; stop the benchmark')
    if response.stop_reason == 'max_tokens':
        raise ValueError('Provider output limit reached; no partial answer was published')
    return message
