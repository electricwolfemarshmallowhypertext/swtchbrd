"""Bounded per-client sliding-window limits for the single-worker deployment."""
import math
import time
from collections import deque
from threading import Lock


class RateLimiter:
    def __init__(self, window_seconds=60, max_keys=10000, clock=time.monotonic):
        self.window_seconds, self.max_keys, self.clock = window_seconds, max_keys, clock
        self.buckets = {}
        self.lock = Lock()

    def check(self, key, limit):
        now = self.clock()
        with self.lock:
            for expired in [k for k, values in self.buckets.items() if values[-1] <= now - self.window_seconds]:
                del self.buckets[expired]
            values = self.buckets.get(key)
            if values is None:
                if len(self.buckets) >= self.max_keys:
                    return 503, max(1, math.ceil(min(v[-1] for v in self.buckets.values()) + self.window_seconds - now))
                values = self.buckets[key] = deque()
            while values and values[0] <= now - self.window_seconds:
                values.popleft()
            if len(values) >= limit:
                return 429, max(1, math.ceil(values[0] + self.window_seconds - now))
            values.append(now)
            return None
