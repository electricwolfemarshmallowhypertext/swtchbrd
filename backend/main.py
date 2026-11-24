import asyncio
import json
import secrets
from contextlib import aclosing, asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import ROOT, Settings, settings
from .fixtures import CUSTOMERS
from .orchestrator import Orchestrator
from .rag import PolicySearch
from .store import Store
from .voice import Voice


class CreateSession(BaseModel):
    scenario: Literal['maya', 'jordan', 'alex'] = 'maya'
    access_code: str = Field(default='', max_length=200)


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    request_id: str = Field(min_length=8, max_length=100)


class Fault(BaseModel):
    fault: Literal['retrieval', 'refund_after_commit']


def create_app(config: Settings = settings, search=None):
    @asynccontextmanager
    async def lifespan(app):
        config.data_dir.mkdir(parents=True, exist_ok=True)
        app.state.store = Store(config.data_dir / 'swtchbrd.sqlite3')
        app.state.rag = search or await asyncio.to_thread(PolicySearch, config)
        app.state.orchestrator = Orchestrator(app.state.store, app.state.rag, config)
        app.state.voice = Voice(config, app.state.store, app.state.orchestrator)
        yield
        if app.state.orchestrator.client:
            await app.state.orchestrator.client.close()
        app.state.rag.close()

    app = FastAPI(title='swtchbrd', lifespan=lifespan)

    @app.middleware('http')
    async def protect(request: Request, call_next):
        if request.method in {'POST', 'PUT', 'DELETE', 'PATCH'} and request.url.path.startswith('/api/'):
            if request.headers.get('x-swtchbrd') != '1':
                return Response('Missing application request header', status_code=403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    def own(request, sid):
        owner = request.cookies.get('swtchbrd_owner', '')
        try:
            session = app.state.store.session(sid)
        except KeyError as exc:
            raise HTTPException(404, 'Session not found') from exc
        if not owner or not secrets.compare_digest(session['owner'], Store.owner_hash(owner)):
            raise HTTPException(404, 'Session not found')
        return session

    @app.get('/api/health')
    async def health():
        return {'status': 'ok', 'mode': 'live' if app.state.orchestrator.client else 'fixture', 'voice_configured': app.state.voice.configured, 'rag': 'qdrant-cloud' if config.qdrant_url else 'qdrant-local', 'model': config.anthropic_model, 'access_code_required': bool(config.demo_access_code)}

    @app.get('/api/scenarios')
    async def scenarios():
        return CUSTOMERS  # Explicitly public synthetic demo data; never production identities.

    @app.post('/api/sessions')
    async def create(body: CreateSession, request: Request, response: Response):
        if config.demo_access_code and not secrets.compare_digest(body.access_code, config.demo_access_code):
            raise HTTPException(403, 'Demo access code required')
        owner = request.cookies.get('swtchbrd_owner') or secrets.token_urlsafe(32)
        sid = app.state.store.create(owner, body.scenario)
        response.set_cookie('swtchbrd_owner', owner, httponly=True, samesite='strict', secure=config.secure_cookie, max_age=60*60*24*7)
        return app.state.store.snapshot(sid)

    @app.get('/api/sessions/{sid}')
    async def snapshot(sid: str, request: Request):
        own(request, sid)
        return app.state.store.snapshot(sid)

    @app.post('/api/sessions/{sid}/chat')
    async def chat(sid: str, body: Turn, request: Request):
        own(request, sid)
        if not body.text.strip():
            raise HTTPException(422, 'Message cannot be blank')
        async def stream():
            async with aclosing(app.state.orchestrator.turn(sid, body.text.strip(), body.request_id, 'chat')) as turn:
                async for event in turn:
                    yield json.dumps(event) + '\n'
        return StreamingResponse(stream(), media_type='application/x-ndjson', headers={'X-Accel-Buffering': 'no'})

    @app.get('/api/sessions/{sid}/events')
    async def events(sid: str, request: Request, after: int = 0):
        own(request, sid)
        try:
            cursor = max(after, int(request.headers.get('last-event-id', '0')))
        except ValueError:
            raise HTTPException(400, 'Invalid event cursor')
        async def stream():
            nonlocal cursor
            while not await request.is_disconnected():
                events = app.state.store.events(sid, cursor)
                for event in events:
                    cursor = event['id']
                    yield f"id: {cursor}\ndata: {json.dumps(event)}\n\n"
                if not events:
                    yield ': heartbeat\n\n'
                await asyncio.sleep(0.3)
        return StreamingResponse(stream(), media_type='text/event-stream', headers={'X-Accel-Buffering': 'no'})

    @app.post('/api/sessions/{sid}/fault')
    async def fault(sid: str, body: Fault, request: Request):
        own(request, sid)
        app.state.store.update(sid, fault=body.fault)
        return {'armed': body.fault}

    @app.post('/api/sessions/{sid}/voice/token')
    async def token(sid: str, request: Request):
        own(request, sid)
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
