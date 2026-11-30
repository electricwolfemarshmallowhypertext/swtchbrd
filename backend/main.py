import asyncio
import json
import secrets
from contextlib import aclosing, asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from anyio import CancelScope

from .config import ROOT, Settings, settings
from .fixtures import CUSTOMERS
from .orchestrator import Orchestrator
from .rag import PolicySearch
from .store import Store, StoreBusy, RequestConflict
from .concurrency import EventSlots
from .voice import Voice
from .rate_limit import RateLimiter


class CreateSession(BaseModel):
    scenario: Literal['maya', 'jordan', 'alex'] = 'maya'
    access_code: str = Field(default='', max_length=200)


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    request_id: str = Field(min_length=8, max_length=100)


class Fault(BaseModel):
    fault: Literal['retrieval', 'refund_after_commit']


class ManagedStream(StreamingResponse):
    def __init__(self, *args, cleanup, **kwargs):
        super().__init__(*args, **kwargs)
        self.cleanup = cleanup

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            with CancelScope(shield=True):
                await self.cleanup()


def create_app(config: Settings = settings, search=None):
    @asynccontextmanager
    async def lifespan(app):
        config.data_dir.mkdir(parents=True, exist_ok=True)
        app.state.store = Store(config.data_dir / 'swtchbrd.sqlite3')
        app.state.rag = search or await asyncio.to_thread(PolicySearch, config)
        app.state.orchestrator = Orchestrator(app.state.store, app.state.rag, config)
        app.state.voice = Voice(config, app.state.store, app.state.orchestrator)
        yield
        await app.state.orchestrator.close()
        app.state.rag.close()

    app = FastAPI(title='swtchbrd', lifespan=lifespan)
    app.state.rate_limiter = RateLimiter(config.rate_window_seconds, config.rate_max_keys)
    app.state.event_slots = EventSlots(config.event_stream_limit, config.event_streams_per_owner)

    @app.exception_handler(StoreBusy)
    async def busy(request, exc):
        return JSONResponse({'detail': str(exc)}, status_code=503, headers={'Retry-After': '1'})

    @app.exception_handler(RequestConflict)
    async def conflict(request, exc):
        return JSONResponse({'detail': str(exc)}, status_code=409)

    @app.middleware('http')
    async def protect(request: Request, call_next):
        if request.method in {'POST', 'PUT', 'DELETE', 'PATCH'} and request.url.path.startswith('/api/'):
            if request.headers.get('x-swtchbrd') != '1':
                return Response('Missing application request header', status_code=403)
            path = request.url.path
            bucket = 'sessions' if path == '/api/sessions' else 'voice' if path.startswith('/api/sessions/') and path.endswith('/voice/token') else 'chat' if path.startswith('/api/sessions/') and path.endswith('/chat') else None
            if bucket:
                limit = {'sessions': config.rate_session_limit, 'chat': config.rate_chat_limit, 'voice': config.rate_voice_token_limit}[bucket]
                peer = request.client.host if request.client else 'unknown'
                denied = app.state.rate_limiter.check((peer, bucket), limit)
                if denied:
                    status, retry = denied
                    return JSONResponse({'detail': 'Request limit reached. Retry after the indicated delay.'}, status_code=status, headers={'Retry-After': str(retry), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    async def own(request, sid):
        owner = request.cookies.get('swtchbrd_owner', '')
        try:
            session = (await app.state.store.acall(app.state.store.session, sid))
        except KeyError as exc:
            raise HTTPException(404, 'Session not found') from exc
        if not owner or not secrets.compare_digest(session['owner'], Store.owner_hash(owner)):
            raise HTTPException(404, 'Session not found')
        return session

    @app.get('/api/health')
    async def health():
        provider = app.state.orchestrator.provider
        return {'status': 'ok', 'mode': 'fixture' if provider == 'fixture' else 'live', 'provider': provider, 'voice_configured': app.state.voice.configured, 'rag': 'qdrant-cloud' if config.qdrant_url else 'qdrant-local', 'model': config.ollama_model if provider == 'ollama' else config.anthropic_model if provider == 'anthropic' else config.openrouter_model if provider == 'openrouter' else None, 'access_code_required': bool(config.demo_access_code)}

    @app.get('/api/scenarios')
    async def scenarios():
        return CUSTOMERS  # Explicitly public synthetic demo data; never production identities.

    @app.get('/api/knowledge/{document_id}', response_class=PlainTextResponse)
    async def source_document(document_id: str, content_hash: str):
        source = app.state.rag.source(document_id, content_hash)
        if source is None:
            raise HTTPException(404, 'This document version is not in the current index')
        return source

    @app.post('/api/sessions')
    async def create(body: CreateSession, request: Request, response: Response):
        if config.demo_access_code and not secrets.compare_digest(body.access_code, config.demo_access_code):
            raise HTTPException(403, 'Demo access code required')
        owner = request.cookies.get('swtchbrd_owner') or secrets.token_urlsafe(32)
        sid = (await app.state.store.acall(app.state.store.create, owner, body.scenario))
        response.set_cookie('swtchbrd_owner', owner, httponly=True, samesite='strict', secure=config.secure_cookie, max_age=60*60*24*7)
        return (await app.state.store.acall(app.state.store.snapshot, sid))

    @app.get('/api/sessions/{sid}')
    async def snapshot(sid: str, request: Request):
        await own(request, sid)
        return (await app.state.store.acall(app.state.store.snapshot, sid))

    @app.post('/api/sessions/{sid}/chat')
    async def chat(sid: str, body: Turn, request: Request):
        await own(request, sid)
        if not body.text.strip():
            raise HTTPException(422, 'Message cannot be blank')
        turn = app.state.orchestrator.turn(sid, body.text.strip(), body.request_id, 'chat')
        try:
            first = await anext(turn)
            if first['kind'] == 'error' and first['data'].get('retryable'):
                await turn.aclose()
                raise StoreBusy(first['data']['message'])
        except BaseException:
            with CancelScope(shield=True):
                await turn.aclose()
            raise
        async def stream():
            yield json.dumps(first) + '\n'
            async with aclosing(turn):
                async for event in turn:
                    yield json.dumps(event) + '\n'
        return ManagedStream(stream(), cleanup=turn.aclose, media_type='application/x-ndjson', headers={'X-Accel-Buffering': 'no'})

    @app.get('/api/sessions/{sid}/events')
    async def events(sid: str, request: Request, after: int = 0):
        session = await own(request, sid)
        try:
            cursor = max(after, int(request.headers.get('last-event-id', '0')))
        except ValueError:
            raise HTTPException(400, 'Invalid event cursor')
        owner = session['owner']
        denied = app.state.event_slots.acquire(owner)
        if denied:
            raise HTTPException(denied, 'Event connection limit reached. Retry shortly.', headers={'Retry-After': '1'})
        async def stream():
            nonlocal cursor
            try:
                while not await request.is_disconnected():
                    events = (await app.state.store.acall(app.state.store.events, sid, cursor))
                    for event in events:
                        cursor = event['id']
                        yield f"id: {cursor}\ndata: {json.dumps(event)}\n\n"
                    if not events:
                        yield ': heartbeat\n\n'
                    await asyncio.sleep(0.3)
            except StoreBusy:
                yield 'event: error\ndata: {"message":"Database busy; reconnect shortly","retryable":true}\n\n'
        async def release():
            app.state.event_slots.release(owner)
        return ManagedStream(stream(), cleanup=release, media_type='text/event-stream', headers={'X-Accel-Buffering': 'no'})

    @app.post('/api/sessions/{sid}/fault')
    async def fault(sid: str, body: Fault, request: Request):
        await own(request, sid)
        (await app.state.store.acall(app.state.store.update, sid, fault=body.fault))
        return {'armed': body.fault}

    @app.post('/api/sessions/{sid}/voice/token')
    async def token(sid: str, request: Request):
        await own(request, sid)
        return await app.state.voice.token(sid)

    @app.websocket('/ws/elevenlabs')
    async def websocket(socket: WebSocket):
        if not app.state.voice.configured:
            await socket.close(code=1008)
            return
        await app.state.voice.handle(socket)

    if (ROOT / 'frontend/dist').exists():
        app.mount('/', StaticFiles(directory=ROOT / 'frontend/dist', html=True), name='frontend')
    return app


app = create_app()
