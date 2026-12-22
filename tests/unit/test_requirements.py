from aipr.execution.requirements import unmet


def test_a_newer_version_meets_the_requirement() -> None:
    assert unmet([("python", "3.10")], (3, 12, 1)) == []


def test_a_shorter_requested_version_is_padded_with_zeros() -> None:
    assert unmet([("python", "3")], (3, 0, 0)) == []


def test_an_older_version_is_reported_with_what_was_found() -> None:
    assert unmet([("python", "99")], (3, 12, 1)) == ["interpreter python>=99 (found 3.12.1)"]


def test_every_unmet_requirement_is_reported() -> None:
    assert len(unmet([("python", "4"), ("python", "3.99")], (3, 12, 1))) == 2
