"""Unit tests of the lines aipr make prints for each attempt."""

from aipr.authoring.answer import Rejection
from aipr.cli.make import _log_line
from aipr.ports import MakeAttempt


def test_an_accepted_attempt_is_ok() -> None:
    assert _log_line(MakeAttempt(number=1), None) == "attempt 1: ok"


def test_one_problem_is_one_error() -> None:
    attempt = MakeAttempt(number=2, problems=("missing_end",))
    assert _log_line(attempt, Rejection(("missing_end",), "missing_end")) == (
        "attempt 2: 1 error: missing_end"
    )


def test_several_problems_are_errors_with_their_text_as_it_goes_back() -> None:
    attempt = MakeAttempt(number=1, problems=("one", "two"))
    assert _log_line(attempt, Rejection(("one", "two"), "one\ntwo")) == (
        "attempt 1: 2 errors: one\ntwo"
    )


def test_an_agent_that_did_not_run_gives_its_cause_without_a_count() -> None:
    cause = "the agent command did not run: no such file"
    attempt = MakeAttempt(number=1, problems=(cause,), answered=False)
    assert _log_line(attempt, Rejection((cause,), cause)) == (
        "attempt 1: the agent command did not run: no such file"
    )
