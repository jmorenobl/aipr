"""A run that fails at any question and is resumed ends as a run that did not fail."""

from pathlib import Path

import pytest

from aipr import api
from tests.unit.resuming import CALLS, as_list, resume_nested, run_nested, write_folder


@pytest.fixture
def loaded(tmp_path: Path) -> api.LoadedProcedure:
    return api.load(write_folder(tmp_path))


def _status(entry: api.JsonValue) -> api.JsonValue:
    assert isinstance(entry, dict)
    return entry["status"]


def test_a_run_that_does_not_fail_asks_the_questions_the_tests_count_on(
    loaded: api.LoadedProcedure,
) -> None:
    clean = run_nested(loaded)
    assert (clean.result.status, len(clean.asked)) == ("done", CALLS)


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resumed_run_has_the_result_and_the_state_of_one_that_did_not_fail(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    clean = run_nested(loaded)
    failed = run_nested(loaded, fail_at=failing_question)
    assert failed.result.status == "failed"

    resumed = resume_nested(loaded, failed.run_file)

    assert (resumed.result.status, resumed.result.result) == ("done", clean.result.result)
    assert resumed.run_file["state"] == clean.run_file["state"]
    assert resumed.run_file["result"] == clean.run_file["result"]


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resume_asks_the_questions_the_failed_run_had_left_as_they_were(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    failed = run_nested(loaded, fail_at=failing_question)

    resumed = resume_nested(loaded, failed.run_file)

    assert failed.asked[:failing_question] + resumed.asked == run_nested(loaded).asked


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resumed_trace_is_the_one_that_did_not_fail_with_the_failed_entry_kept(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    failed = run_nested(loaded, fail_at=failing_question)

    trace = as_list(resume_nested(loaded, failed.run_file).run_file["trace"])

    clean_trace = as_list(run_nested(loaded).run_file["trace"])
    assert [entry for entry in trace if _status(entry) == "ok"] == clean_trace
    assert [_status(entry) for entry in trace].count("failed") == 1
