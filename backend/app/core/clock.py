"""The one place that knows the current time, so tests can replace it."""
from datetime import UTC, datetime


def now() -> datetime:
    return datetime.now(UTC)
