import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    """Sliding window limiter kept in memory. Fine for one server process."""

    def __init__(self, limit, window_s=60):
        self.limit = limit
        self.window_s = window_s
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key):
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True