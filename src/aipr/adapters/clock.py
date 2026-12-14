"""The clock the bench reads, behind one function so a test can replace it."""

import time


def monotonic() -> float:
    """Seconds from a clock that never goes back."""
    return time.monotonic()
