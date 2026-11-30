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


async def test_setup_creates_bounded_engine_and_verifies_readback(system, monkeypatch, capsys):
    import json
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    import scripts.setup_voice as setup
    config, _, _ = system
    config.elevenlabs_api_key = 'test-key'
    config.elevenlabs_engine_id = ''
    config.public_url = 'https://support.example.test'
    engine_config = json.loads(json.dumps(options_for(config)), object_hook=lambda d: SimpleNamespace(**d))
    engine_config.speech_engine.request_headers = {'x-swtchbrd-grant': SimpleNamespace(variable_name='secret__swtchbrd_grant')}
    engine = SimpleNamespace(engine_id='seng_test', config=engine_config)
    client = SimpleNamespace(speech_engine=SimpleNamespace(create=AsyncMock(return_value=engine), get=AsyncMock(return_value=engine)))
    monkeypatch.setattr(setup, 'settings', config)
    monkeypatch.setattr(setup, 'AsyncElevenLabs', lambda **kwargs: client)
    await setup.main()
    options = client.speech_engine.create.call_args.kwargs
    assert options['call_limits'] == {'agent_concurrency_limit': 2, 'daily_limit': 20, 'bursting_enabled': False}
    assert options['request_options']['max_retries'] == 0
    client.speech_engine.get.assert_awaited_once()
    assert '"voice_enabled": false' in capsys.readouterr().out
    assert config.enable_voice is False


def test_engine_limits_fail_closed(system):
    import json
    from types import SimpleNamespace
    import pytest
    from backend.voice import validate_engine_limits
    config, _, _ = system
    engine = json.loads(json.dumps(options_for(config)), object_hook=lambda d: SimpleNamespace(**d))
    engine.speech_engine.request_headers = {'x-swtchbrd-grant': SimpleNamespace(variable_name='secret__swtchbrd_grant')}
    validate_engine_limits(engine, config)
    for field, bad in [('daily_limit', -1), ('daily_limit', 21), ('agent_concurrency_limit', -1), ('agent_concurrency_limit', 3), ('bursting_enabled', True)]:
        old = getattr(engine.call_limits, field)
        setattr(engine.call_limits, field, bad)
        with pytest.raises(ValueError, match='daily/concurrency'):
            validate_engine_limits(engine, config)
        setattr(engine.call_limits, field, old)
    engine.conversation.max_duration_seconds = 181
    with pytest.raises(ValueError, match='duration'):
        validate_engine_limits(engine, config)
