"""The clock the bench reads, behind one function so a test can replace it."""


def monotonic() -> float:
    """Seconds from a clock that never goes back."""
    raise NotImplementedError
