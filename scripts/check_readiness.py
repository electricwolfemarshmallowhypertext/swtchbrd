"""Offline configuration check. Prints presence/status only; never contacts a provider."""
import json
from urllib.parse import urlsplit

from backend.config import ROOT, settings


def readiness(config=settings):
    url = urlsplit(config.public_url)
    public = url.scheme == 'https' and bool(url.hostname) and url.hostname not in {'localhost', '127.0.0.1', '::1'}
    blockers = []
    for present, label in [(bool(config.elevenlabs_api_key), 'ElevenLabs API key'), (bool(config.elevenlabs_engine_id), 'Authenticated Speech Engine ID'), (public, 'Public HTTPS/WebSocket endpoint'), (config.secure_cookie, 'Secure cookie enabled for public deployment'), (bool(config.demo_access_code), 'Public demo access code')]:
        if not present:
            blockers.append(label)
    return {'provider_calls': 0, 'saved_provider': config.llm_provider, 'live_ai_enabled': config.enable_live_ai, 'voice_enabled': config.enable_voice, 'openrouter_key_present': bool(config.openrouter_api_key), 'anthropic_key_present': bool(config.anthropic_api_key), 'elevenlabs_key_present': bool(config.elevenlabs_api_key), 'engine_id_present': bool(config.elevenlabs_engine_id), 'public_https_configured': public, 'voice_setup_missing': blockers, 'account_entitlement_and_credits': 'Unverified: requires authorized account inspection', 'live_audio_acceptance': 'Not run', 'rate_limits': {'window_seconds': config.rate_window_seconds, 'sessions': config.rate_session_limit, 'chat': config.rate_chat_limit, 'voice_tokens': config.rate_voice_token_limit, 'max_client_buckets': config.rate_max_keys}, 'budget_limits': {'daily_usd': config.daily_budget_usd, 'session_usd': config.session_budget_usd, 'run_usd': config.run_budget_usd}, 'local_embeddings_present': (ROOT / 'data/models/bge-small-en-v1.5/.complete').exists()}


if __name__ == '__main__':
    print(json.dumps(readiness(), indent=2))
