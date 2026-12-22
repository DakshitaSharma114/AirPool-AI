import pytest

from app.core.ratelimit import MinIntervalThrottle, SlidingWindowLimiter, TooBusy, TTLCache


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_blocks_after_the_limit_and_recovers():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=3, window_seconds=60, clock=clock)
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]
    clock.now += 61
    assert limiter.allow("a")


def test_limiter_counts_each_user_separately():
    limiter = SlidingWindowLimiter(limit=1, window_seconds=60, clock=FakeClock())
    assert limiter.allow("a") and limiter.allow("b")
    assert not limiter.allow("a")


def test_throttle_spaces_calls_apart():
    clock, slept = FakeClock(), []
    throttle = MinIntervalThrottle(1.0, max_wait=3, clock=clock, sleep=slept.append)
    for _ in range(3):
        throttle.wait()
    assert slept == [1.0, 2.0]  # the first call goes straight through


def test_throttle_gives_up_when_the_lane_is_too_backed_up():
    throttle = MinIntervalThrottle(1.0, max_wait=2, clock=FakeClock(), sleep=lambda s: None)
    for _ in range(3):
        throttle.wait()
    with pytest.raises(TooBusy):
        throttle.wait()


def test_throttle_does_not_wait_after_a_quiet_period():
    clock, slept = FakeClock(), []
    throttle = MinIntervalThrottle(1.0, clock=clock, sleep=slept.append)
    throttle.wait()
    clock.now += 10
    throttle.wait()
    assert slept == []


def test_cache_expires_and_evicts_the_oldest():
    clock = FakeClock()
    cache = TTLCache(ttl=10, max_size=2, clock=clock)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)  # pushes out "a"
    assert cache.get("a") is None and cache.get("b") == 2 and cache.get("c") == 3
    clock.now += 11
    assert cache.get("b") is None


def test_cache_remembers_empty_results():
    cache = TTLCache(ttl=10)
    cache.set("nothing", [])
    assert cache.get("nothing") == []  # an empty list is a real answer, not a miss
