"""The clock the bench reads, behind one function so a test can replace it."""

import time
from datetime import UTC, datetime


def monotonic() -> float:
    """Seconds from a clock that never goes back."""
    return time.monotonic()


def now() -> datetime:
    """The current wall-clock time, with a UTC zone."""
    return datetime.now(UTC)
