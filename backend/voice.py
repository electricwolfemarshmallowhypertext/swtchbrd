import asyncio
import hashlib
import json
from contextlib import aclosing

from elevenlabs import AsyncElevenLabs
from elevenlabs.core.api_error import ApiError
import httpx
from fastapi import HTTPException, WebSocket


def validate_engine_limits(config, settings):
    if config is None:
        raise ValueError('Speech Engine configuration is missing')
    header = (config.speech_engine.request_headers or {}).get('x-swtchbrd-grant')
    limits = getattr(config, 'call_limits', None)
    if not config.auth.enable_auth or not 0 < config.conversation.max_duration_seconds <= settings.voice_max_seconds or getattr(header, 'variable_name', None) != 'secret__swtchbrd_grant':
        raise ValueError('Speech Engine must require authentication, session grants and the configured duration cap')
    if limits is None or not 0 < limits.daily_limit <= settings.voice_daily_limit or not 0 < limits.agent_concurrency_limit <= settings.voice_concurrency_limit or limits.bursting_enabled:
        raise ValueError('Speech Engine must enforce daily/concurrency limits with bursting disabled')


class Voice:
    def __init__(self, settings, store, orchestrator):
        self.settings, self.store, self.orchestrator = settings, store, orchestrator
        self.client = AsyncElevenLabs(api_key=settings.elevenlabs_api_key) if settings.elevenlabs_api_key else None
        self.engine = None

    @property
    def configured(self):
        return bool(self.settings.enable_voice and self.client and self.settings.elevenlabs_engine_id)

    async def resource(self):
        if not self.configured:
            raise HTTPException(503, 'Configure ELEVENLABS_API_KEY and ELEVENLABS_ENGINE_ID to enable real voice.')
        if not self.engine:
            self.engine = await self.client.speech_engine.get(self.settings.elevenlabs_engine_id, request_options={'max_retries': 0, 'timeout_in_seconds': 15})
        return self.engine

    async def token(self, sid):
        try:
            return await self._token(sid)
        except HTTPException:
            raise
        except (ApiError, httpx.HTTPError, TimeoutError) as exc:
            status = 429 if getattr(exc, 'status_code', None) == 429 else 503
            (await self.store.acall(self.store.event, sid, 'voice-token', 'voice.failed', {'error_type': type(exc).__name__, 'status': status, 'reservation_policy': 'Any existing reservation is retained'}))
            raise HTTPException(status, 'Voice provider unavailable. No voice session was started; retry later. Existing reservations are retained.', headers={'Retry-After': '30'}) from exc

    async def _token(self, sid):
        engine = await self.resource()
        # Refuse a public/unbounded engine: browser-only timeouts are not spending controls.
        try:
            validate_engine_limits(engine.config, self.settings)
        except ValueError as exc:
            raise HTTPException(503, str(exc)) from exc
        amount = self.settings.voice_max_seconds / 60 * self.settings.voice_usd_per_minute
        try:
            reservation = (await self.store.acall(self.store.reserve, sid, 'elevenlabs', amount, self.settings))
        except ValueError as exc:
            raise HTTPException(429, str(exc)) from exc
        response = await self.client.conversational_ai.conversations.get_webrtc_token(agent_id=self.settings.elevenlabs_engine_id, request_options={'max_retries': 0, 'timeout_in_seconds': 15})
        grant = (await self.store.acall(self.store.grant, sid))
        (await self.store.acall(self.store.event, sid, reservation, 'voice.reserved', {'max_seconds': self.settings.voice_max_seconds, 'reserved_cost_usd': amount, 'actual_cost_usd': None, 'note': 'Conservative reservation. Actual credits and billing are reported by ElevenLabs.'}))
        return {'token': response.token, 'grant': grant, 'max_seconds': self.settings.voice_max_seconds}

    async def handle(self, websocket: WebSocket):
        engine = await self.resource()
        if not engine.verify_request(dict(websocket.headers)):
            await websocket.close(code=1008)
            return
        grant = websocket.headers.get('x-swtchbrd-grant', '')
        sid = (await self.store.acall(self.store.grant_session, grant))
        if not sid:
            await websocket.close(code=1008)
            return
        await websocket.accept()
        session = engine.create_session(websocket)

        async def initialized(conversation_id):
            await self.store.acall(self.store.bind, sid, grant, conversation_id)
            await self.store.acall(self.store.event, sid, conversation_id, 'voice.connected', {'conversation_id': conversation_id})

        async def transcript(messages):
            if (await self.store.acall(self.store.voice_session, session.conversation_id)) != sid:
                session.close()
                return
            user_messages = [m for m in messages if m.role == 'user']
            if not user_messages:
                return
            text = user_messages[-1].content.strip()
            if not text or len(text) > 2000:
                await session.send_response('Please keep your request under two thousand characters.')
                return
            # Ignore vendor history as authority. SQLite supplies history for both interfaces.
            key = hashlib.sha256(json.dumps([(m.role, m.content) for m in messages]).encode()).hexdigest()
            async def chunks():
                async with aclosing(self.orchestrator.turn(sid, text, 'voice-' + key, 'voice')) as stream:
                    async for event in stream:
                        if event['kind'] == 'delta':
                            yield event['data']['text']
            async with aclosing(chunks()) as output:
                await session.send_response(output)

        async def ended():
            sid = await self.store.acall(self.store.voice_session, session.conversation_id)
            if sid:
                await self.store.acall(self.store.event, sid, session.conversation_id, 'voice.disconnected', {})

        session.on('init', initialized)
        session.on('user_transcript', transcript)
        session.on('close', ended)
        session.on('disconnected', ended)
        try:
            await asyncio.wait_for(session.run(), timeout=self.settings.voice_max_seconds + 15)
        except (TimeoutError, asyncio.CancelledError):
            session.close()
            raise
        finally:
            session.close()
