import hashlib
import json
import secrets
import sqlite3
import time
from threading import Lock
from functools import partial
import anyio
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class StoreBusy(RuntimeError):
    """Transient database contention; never retry business actions implicitly."""


class RequestConflict(ValueError):
    pass


class Store:
    write_wait_seconds = 5.0

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._writer = Lock()
        # SQLite has one writer. Serialize short async DB calls off the event loop.
        self._db_limiter = anyio.CapacityLimiter(1)
        with self.db() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, scenario TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'NEW', verified INTEGER NOT NULL DEFAULT 0,
                    pending TEXT, evidence TEXT, fault TEXT, attempts INTEGER NOT NULL DEFAULT 0,
                    created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, role TEXT NOT NULL,
                    text TEXT NOT NULL, channel TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, trace TEXT NOT NULL,
                    kind TEXT NOT NULL, data TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS refunds (
                    session_id TEXT NOT NULL, transaction_id TEXT NOT NULL, receipt TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL, created REAL NOT NULL,
                    PRIMARY KEY(session_id, transaction_id));
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, reason TEXT NOT NULL,
                    details TEXT NOT NULL, created REAL NOT NULL, UNIQUE(session_id, reason));
                CREATE TABLE IF NOT EXISTS requests (
                    session_id TEXT NOT NULL, request_id TEXT NOT NULL, text TEXT NOT NULL,
                    status TEXT NOT NULL, PRIMARY KEY(session_id, request_id));
                CREATE TABLE IF NOT EXISTS spend (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, provider TEXT NOT NULL,
                    reserved REAL NOT NULL, actual REAL, day TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS voice_links (
                    conversation_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, grant_id TEXT NOT NULL UNIQUE);
                CREATE TABLE IF NOT EXISTS voice_grants (
                    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, expires REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS messages_session_created ON messages(session_id, created);
                CREATE INDEX IF NOT EXISTS events_session_id ON events(session_id, id);
                CREATE INDEX IF NOT EXISTS spend_session ON spend(session_id);
                CREATE INDEX IF NOT EXISTS spend_day ON spend(day);
            ''')
            # A killed process cannot resume an in-flight provider stream.
            db.execute("UPDATE messages SET status='interrupted' WHERE status='streaming'")
            db.execute("UPDATE requests SET status='interrupted' WHERE status='running'")

    @contextmanager
    def _write_slot(self):
        if not self._writer.acquire(timeout=self.write_wait_seconds):
            raise StoreBusy('Database busy. Retry shortly; committed actions are preserved.')
        try:
            yield
        finally:
            self._writer.release()

    @contextmanager
    def db(self, *, write=True):
        # Both tool workers and async store calls share this transaction boundary.
        # Never hold the writer slot around retrieval or provider requests.
        with self._write_slot() if write else nullcontext():
            db = sqlite3.connect(self.path, timeout=0.25)
            db.row_factory = sqlite3.Row
            try:
                with db:
                    yield db
            except sqlite3.OperationalError as exc:
                if getattr(exc, 'sqlite_errorcode', 0) & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    raise StoreBusy('Database busy. Retry shortly; committed actions are preserved.') from exc
                raise
            finally:
                db.close()

    async def acall(self, function, *args, **kwargs):
        return await anyio.to_thread.run_sync(partial(function, *args, **kwargs), limiter=self._db_limiter)

    @staticmethod
    def owner_hash(owner: str) -> str:
        return hashlib.sha256(owner.encode()).hexdigest()

    def create(self, owner: str, scenario: str) -> str:
        sid = uuid4().hex
        with self.db() as db:
            db.execute('INSERT INTO sessions(id,owner,scenario,created) VALUES(?,?,?,?)', (sid, self.owner_hash(owner), scenario, time.time()))
        return sid

    def session(self, sid: str) -> dict:
        with self.db(write=False) as db:
            row = db.execute('SELECT * FROM sessions WHERE id=?', (sid,)).fetchone()
        if not row:
            raise KeyError(sid)
        return dict(row)

    def update(self, sid: str, **values):
        allowed = {'state', 'verified', 'pending', 'evidence', 'fault', 'attempts'}
        if not values.keys() <= allowed:
            raise ValueError('Invalid state field')
        with self.db() as db:
            db.execute(f"UPDATE sessions SET {','.join(k+'=?' for k in values)} WHERE id=?", (*values.values(), sid))

    def event(self, sid: str, trace: str, kind: str, data: dict) -> dict:
        created = time.time()
        with self.db() as db:
            cursor = db.execute('INSERT INTO events(session_id,trace,kind,data,created) VALUES(?,?,?,?,?)', (sid, trace, kind, json.dumps(data), created))
            return {'id': cursor.lastrowid, 'trace': trace, 'kind': kind, 'data': data, 'created': created}

    def events(self, sid: str, after: int = 0) -> list:
        with self.db(write=False) as db:
            rows = db.execute('SELECT * FROM events WHERE session_id=? AND id>? ORDER BY id LIMIT 500', (sid, after)).fetchall()
        return [{**dict(r), 'data': json.loads(r['data'])} for r in rows]

    def message(self, sid: str, role: str, text: str, channel: str, status='complete') -> str:
        mid = uuid4().hex
        with self.db() as db:
            db.execute('INSERT INTO messages VALUES(?,?,?,?,?,?,?)', (mid, sid, role, text, channel, status, time.time()))
        return mid

    def finish_message(self, mid: str, text: str, status: str):
        with self.db() as db:
            db.execute('UPDATE messages SET text=?,status=? WHERE id=?', (text, status, mid))

    def history(self, sid: str) -> list:
        with self.db(write=False) as db:
            return [dict(r) for r in db.execute('SELECT * FROM messages WHERE session_id=? ORDER BY created,rowid', (sid,))]

    def claim(self, sid: str, rid: str, text: str) -> bool:
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT text FROM requests WHERE session_id=? AND request_id=?', (sid, rid)).fetchone()
            if existing:
                if existing['text'] != text:
                    raise RequestConflict('Request ID reused with different text')
                return False
            db.execute('INSERT INTO requests VALUES(?,?,?,?)', (sid, rid, text, 'running'))
        return True

    def recover_session(self, sid: str):
        # Called only while the orchestrator holds this session's lock. A prior
        # stream may have lost its final status write during database contention.
        with self.db() as db:
            db.execute("UPDATE messages SET status='interrupted' WHERE session_id=? AND status='streaming'", (sid,))
            db.execute("UPDATE requests SET status='interrupted' WHERE session_id=? AND status='running'", (sid,))

    def finish_request(self, sid: str, rid: str, status: str):
        with self.db() as db:
            db.execute('UPDATE requests SET status=? WHERE session_id=? AND request_id=?', (status, sid, rid))

    def reserve(self, sid: str, provider: str, amount: float, settings) -> str:
        day = datetime.now(timezone.utc).date().isoformat()
        if amount <= 0:
            raise ValueError('A positive cost rate is required')
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            daily = db.execute('SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM spend WHERE day=?', (day,)).fetchone()[0]
            session = db.execute('SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM spend WHERE session_id=?', (sid,)).fetchone()[0]
            if daily + amount > settings.daily_budget_usd or session + amount > settings.session_budget_usd:
                raise ValueError('Configured API budget reached. Start no further paid calls.')
            if settings.run_budget_usd is not None:
                total = db.execute('SELECT COALESCE(SUM(COALESCE(actual,reserved)),0) FROM spend').fetchone()[0]
                if total + amount > settings.run_budget_usd:
                    raise ValueError('Configured run budget reached. Start no further paid calls.')
            key = uuid4().hex
            db.execute('INSERT INTO spend VALUES(?,?,?,?,?,?)', (key, sid, provider, amount, None, day))
            return key

    def settle(self, key: str, amount: float):
        with self.db() as db:
            db.execute('UPDATE spend SET actual=? WHERE id=?', (amount, key))

    def snapshot(self, sid: str) -> dict:
        session = self.session(sid)
        session.pop('owner')
        with self.db(write=False) as db:
            refunds = [dict(r) for r in db.execute('SELECT * FROM refunds WHERE session_id=?', (sid,))]
            tickets = [{**dict(r), 'details': json.loads(r['details'])} for r in db.execute('SELECT * FROM tickets WHERE session_id=?', (sid,))]
            spend = [dict(r) for r in db.execute('SELECT provider,reserved,actual FROM spend WHERE session_id=?', (sid,))]
        return {'session': session, 'messages': self.history(sid), 'refunds': refunds, 'tickets': tickets, 'spend': spend}

    def grant(self, sid: str) -> str:
        grant = secrets.token_urlsafe(32)
        with self.db() as db:
            db.execute('INSERT INTO voice_grants VALUES(?,?,?)', (grant, sid, time.time() + 120))
        return grant

    def bind(self, sid: str, grant: str, conversation: str):
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            existing = db.execute('SELECT * FROM voice_links WHERE conversation_id=? AND session_id=? AND grant_id=?', (conversation, sid, grant)).fetchone()
            if existing:
                return
            row = db.execute('SELECT * FROM voice_grants WHERE id=? AND session_id=?', (grant, sid)).fetchone()
            if not row or row['expires'] < time.time():
                raise ValueError('Voice connection grant expired')
            db.execute('INSERT INTO voice_links VALUES(?,?,?)', (conversation, sid, grant))
            db.execute('DELETE FROM voice_grants WHERE id=?', (grant,))

    def grant_session(self, grant: str) -> str | None:
        with self.db(write=False) as db:
            row = db.execute('SELECT session_id FROM voice_grants WHERE id=? AND expires>?', (grant, time.time())).fetchone()
            if not row:
                row = db.execute('SELECT session_id FROM voice_links WHERE grant_id=?', (grant,)).fetchone()
        return row['session_id'] if row else None

    def voice_session(self, conversation: str) -> str | None:
        with self.db(write=False) as db:
            row = db.execute('SELECT session_id FROM voice_links WHERE conversation_id=?', (conversation,)).fetchone()
        return row['session_id'] if row else None
