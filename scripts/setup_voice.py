"""Create or update an authenticated Speech Engine after setting PUBLIC_URL and the API key."""
import asyncio
import argparse
import json

from elevenlabs import AsyncElevenLabs

from backend.config import settings


def options_for(config):
    return {
        'name': 'swtchbrd',
        'speech_engine': {
            'ws_url': config.public_url.replace('https://', 'wss://', 1).rstrip('/') + '/ws/elevenlabs',
            'request_headers': {'x-swtchbrd-grant': {'variable_name': 'secret__swtchbrd_grant'}},
        },
        'auth': {'enable_auth': True},
        'conversation': {'max_duration_seconds': config.voice_max_seconds, 'client_events': ['audio', 'interruption', 'agent_response', 'user_transcript']},
        'privacy': {'record_voice': False},
        'call_limits': {'agent_concurrency_limit': 2, 'daily_limit': 20, 'bursting_enabled': False},
    }


async def main(dry_run=False):
    options = options_for(settings)
    if dry_run:
        print(json.dumps({'dry_run': True, 'provider_calls': 0, 'public_https_configured': settings.public_url.startswith('https://'), 'options': options}, indent=2))
        return
    if not settings.elevenlabs_api_key or not settings.public_url.startswith('https://'):
        raise SystemExit('Set ELEVENLABS_API_KEY and an HTTPS PUBLIC_URL in .env first.')
    client = AsyncElevenLabs(api_key=settings.elevenlabs_api_key)
    if settings.elevenlabs_engine_id:
        await client.speech_engine.update(settings.elevenlabs_engine_id, **options)
        engine_id = settings.elevenlabs_engine_id
    else:
        response = await client.speech_engine.create(**options)
        engine_id = response.engine_id
    print(json.dumps({'ELEVENLABS_ENGINE_ID': engine_id, 'next': 'Put this ID in .env and restart the backend. Confirm Speech Engine billing/credits in your ElevenLabs dashboard.'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Preview configuration without provider access or mutation')
    asyncio.run(main(parser.parse_args().dry_run))
