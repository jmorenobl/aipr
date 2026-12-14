from aipr.model import Loop


def _loop(until: str) -> Loop:
    return Loop("fixing", until, 3, False, ("check",), "end", 1, 1)


def test_until_on_an_aggregation_splits_key_and_aggregation() -> None:
    loop = _loop("summary.all_pass")

    assert (loop.until_key, loop.until_aggregation) == ("summary", "all_pass")


def test_until_on_a_plain_key_has_no_aggregation() -> None:
    loop = _loop("passed")

    assert (loop.until_key, loop.until_aggregation) == ("passed", "")
