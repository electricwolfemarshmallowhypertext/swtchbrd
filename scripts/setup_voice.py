"""Create or update an authenticated Speech Engine after setting PUBLIC_URL and the API key."""
import asyncio
import argparse
import json
from urllib.parse import urlsplit

from dotenv import set_key

from elevenlabs import AsyncElevenLabs

from backend.config import ROOT, settings
from backend.voice import validate_engine_limits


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
        'call_limits': {'agent_concurrency_limit': config.voice_concurrency_limit, 'daily_limit': config.voice_daily_limit, 'bursting_enabled': False},
    }


async def main(dry_run=False, public_url=None, save_id=False):
    config = settings.model_copy(update={'public_url': public_url}) if public_url else settings
    options = options_for(config)
    if dry_run:
        print(json.dumps({'dry_run': True, 'provider_calls': 0, 'public_https_configured': config.public_url.startswith('https://'), 'options': options}, indent=2))
        return
    url = urlsplit(config.public_url)
    if not config.elevenlabs_api_key or url.scheme != 'https' or not url.hostname or url.hostname in {'localhost', '127.0.0.1', '::1'} or url.username or url.password or url.query or url.fragment or url.path not in {'', '/'}:
        raise SystemExit('Set ELEVENLABS_API_KEY and a public HTTPS origin first.')
    client = AsyncElevenLabs(api_key=config.elevenlabs_api_key)
    request_options = {'max_retries': 0, 'timeout_in_seconds': 20}
    if config.elevenlabs_engine_id:
        await client.speech_engine.update(config.elevenlabs_engine_id, **options, request_options=request_options)
        engine_id = config.elevenlabs_engine_id
    else:
        response = await client.speech_engine.create(**options, request_options=request_options)
        engine_id = response.engine_id
    # Save immediately after creation so a failed readback cannot cause a duplicate on retry.
    if save_id:
        set_key(str(ROOT / '.env'), 'ELEVENLABS_ENGINE_ID', engine_id)
    engine = await client.speech_engine.get(engine_id, request_options=request_options)
    validate_engine_limits(engine.config, config)
    if engine.config.speech_engine.ws_url != options['speech_engine']['ws_url'] or engine.config.privacy.record_voice:
        raise ValueError('Speech Engine URL/privacy readback does not match requested configuration')
    print(json.dumps({'ELEVENLABS_ENGINE_ID': engine_id, 'verified_limits': options['call_limits'], 'voice_enabled': config.enable_voice, 'saved_id': save_id, 'next': 'Voice remains disabled. Verify the API key credit quota before live acceptance.'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Preview configuration without provider access or mutation')
    parser.add_argument('--public-url', help='Public HTTPS origin for the engine; does not change local server settings')
    parser.add_argument('--save-id', action='store_true', help='Save the engine ID locally without enabling voice')
    args = parser.parse_args()
    asyncio.run(main(args.dry_run, args.public_url, args.save_id))
