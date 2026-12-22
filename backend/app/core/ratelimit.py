"""Small in-memory limiters and cache. They live in one process, which matches the current
single-server design (see docs/architecture.md); a shared store would be needed for several."""
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from datetime import date


class SlidingWindowLimiter:
    """Allow at most `limit` calls per `window_seconds` for each key (for example, each user)."""

    def __init__(self, limit: int, window_seconds: float,
                 clock: Callable[[], float] = time.monotonic):
        self._limit, self._window, self._clock = limit, window_seconds, clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now)
            return True


class TooBusy(Exception):
    """The shared lane is backed up for longer than we are willing to wait."""


class MinIntervalThrottle:
    """One shared lane: calls are spaced at least `interval` seconds apart.

    Callers wait their turn, up to `max_wait` seconds, and then get TooBusy.
    """

    def __init__(self, interval: float, max_wait: float = 3.0,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._interval, self._max_wait, self._clock, self._sleep = interval, max_wait, clock, sleep
        self._next_slot = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = self._clock()
            slot = max(now, self._next_slot)
            delay = slot - now
            if delay > self._max_wait:
                raise TooBusy
            self._next_slot = slot + self._interval
        if delay > 0:
            self._sleep(delay)


class TTLCache:
    """Remember values for `ttl` seconds, keeping at most `max_size` (oldest dropped first)."""

    def __init__(self, ttl: float, max_size: int = 1000,
                 clock: Callable[[], float] = time.monotonic):
        self._ttl, self._max, self._clock = ttl, max_size, clock
        self._data: OrderedDict = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if self._clock() >= expires:
                del self._data[key]
                return None
            return value

    def set(self, key, value) -> None:
        with self._lock:
            self._data[key] = (self._clock() + self._ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)


class DailyBudget:
    """Allow at most `limit` uses per UTC day, to stay inside a provider's free daily quota."""

    def __init__(self, limit: int, today: Callable[[], date] | None = None):
        from app.core import clock  # imported here so tests can supply their own `today`

        self._limit = limit
        self._today = today or (lambda: clock.now().date())
        self._day, self._used = None, 0
        self._lock = threading.Lock()

    def try_use(self) -> bool:
        with self._lock:
            today = self._today()
            if today != self._day:
                self._day, self._used = today, 0
            if self._used >= self._limit:
                return False
            self._used += 1
            return True
