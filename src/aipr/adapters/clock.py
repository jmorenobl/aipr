"""The clocks of this machine, behind functions so a test can replace them."""

import time
from datetime import UTC, datetime


def monotonic() -> float:
    """Seconds from a clock that never goes back."""
    return time.monotonic()


def now() -> datetime:
    """The current wall-clock time, with a UTC zone."""
    return datetime.now(UTC)


class SystemClock:
    """Reads both clocks through the functions of this module, at call time."""

    def now(self) -> datetime:
        return now()

    def monotonic(self) -> float:
        return monotonic()
