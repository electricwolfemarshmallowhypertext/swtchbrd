"""Single-worker lifetimes for session serialization and owned event streams."""
import asyncio
from weakref import WeakValueDictionary


class SessionLocks(WeakValueDictionary):
    def __getitem__(self, sid):
        lock = self.get(sid)
        if lock is None:
            lock = asyncio.Lock()
            self[sid] = lock
        # Holders and waiters retain strong references; idle locks can disappear.
        return lock


class EventSlots:
    def __init__(self, total, per_owner):
        self.limit, self.per_owner = total, per_owner
        self.owners = {}
        self.total = 0

    def acquire(self, owner):
        if self.owners.get(owner, 0) >= self.per_owner:
            return 429
        if self.total >= self.limit:
            return 503
        self.owners[owner] = self.owners.get(owner, 0) + 1
        self.total += 1
        return None

    def release(self, owner):
        remaining = self.owners[owner] - 1
        if remaining:
            self.owners[owner] = remaining
        else:
            del self.owners[owner]
        self.total -= 1
