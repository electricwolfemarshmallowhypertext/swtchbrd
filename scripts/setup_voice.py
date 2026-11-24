"""Create or update an authenticated Speech Engine after setting PUBLIC_URL and the API key."""
import asyncio
import json

from elevenlabs import AsyncElevenLabs

from backend.config import settings


async def main():
    if not settings.elevenlabs_api_key or not settings.public_url.startswith('https://'):
        raise SystemExit('Set ELEVENLABS_API_KEY and an HTTPS PUBLIC_URL in .env first.')
    client = AsyncElevenLabs(api_key=settings.elevenlabs_api_key)
    options = {
        'name': 'swtchbrd',
        'speech_engine': {
            'ws_url': settings.public_url.replace('https://', 'wss://', 1).rstrip('/') + '/ws/elevenlabs',
            'request_headers': {'x-swtchbrd-grant': {'variable_name': 'secret__swtchbrd_grant'}},
        },
        'auth': {'enable_auth': True},
        'conversation': {'max_duration_seconds': settings.voice_max_seconds, 'client_events': ['audio', 'interruption', 'agent_response', 'user_transcript']},
        'privacy': {'record_voice': False},
        'call_limits': {'agent_concurrency_limit': 2, 'daily_limit': 20, 'bursting_enabled': False},
    }
    if settings.elevenlabs_engine_id:
        await client.speech_engine.update(settings.elevenlabs_engine_id, **options)
        engine_id = settings.elevenlabs_engine_id
    else:
        response = await client.speech_engine.create(**options)
        engine_id = response.engine_id
    print(json.dumps({'ELEVENLABS_ENGINE_ID': engine_id, 'next': 'Put this ID in .env and restart the backend. Confirm Speech Engine billing/credits in your ElevenLabs dashboard.'}))


if __name__ == '__main__':
    asyncio.run(main())
