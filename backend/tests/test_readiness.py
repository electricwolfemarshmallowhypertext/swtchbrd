from unittest.mock import patch

from scripts.check_readiness import readiness
from scripts.setup_voice import main, options_for


def test_offline_readiness_never_exposes_secret_values(system):
    config, _, _ = system
    config.elevenlabs_api_key = 'do-not-display-this-secret'
    result = readiness(config)
    assert result['provider_calls'] == 0 and result['elevenlabs_key_present']
    assert 'do-not-display' not in str(result)
    assert not result['voice_enabled'] and not result['public_https_configured']


async def test_setup_preview_cannot_construct_provider_client(system, capsys):
    config, _, _ = system
    with patch('scripts.setup_voice.settings', config), patch('scripts.setup_voice.AsyncElevenLabs', side_effect=AssertionError('No provider access permitted')):
        await main(dry_run=True)
    assert '"provider_calls": 0' in capsys.readouterr().out
    config.public_url = 'https://support.example.test'
    options = options_for(config)
    assert options['speech_engine']['ws_url'] == 'wss://support.example.test/ws/elevenlabs'
    assert options['auth']['enable_auth']
    assert options['conversation']['max_duration_seconds'] == config.voice_max_seconds
    assert options['privacy']['record_voice'] is False
