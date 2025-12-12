import time
from collections import defaultdict, deque

# Track login attempts per IP
class LoginRateLimiter:
    def __init__(self, window_seconds=60, max_attempts=5):
        self.window = window_seconds
        self.max_attempts = max_attempts
        self.attempts = defaultdict(deque)

    def allow(self, ip: str) -> bool:
        now = time.time()
        q = self.attempts[ip]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.max_attempts:
            return False
        q.append(now)
        return True

# Track messages per client (by username or connection id)
class MessageRateLimiter:
    def __init__(self, window_seconds=60, max_messages=3):
        self.window = window_seconds
        self.max_messages = max_messages
        self.messages = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        q = self.messages[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.max_messages:
            return False
        q.append(now)
        return True
