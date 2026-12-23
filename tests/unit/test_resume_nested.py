"""A run that fails at any question and is resumed ends as a run that did not fail."""

from copy import deepcopy
from pathlib import Path

import pytest

from aipr import api
from tests.unit.resuming import CALLS, INPUTS, Agent, Store, options, ports_for, write_folder


@pytest.fixture
def loaded(tmp_path: Path) -> api.LoadedProcedure:
    return api.load(write_folder(tmp_path))


def _clean_run(loaded: api.LoadedProcedure) -> tuple[api.RunResult, Agent, api.JsonObject]:
    agent, store = Agent(), Store()
    result = api.run(loaded, INPUTS, ports_for(agent, store), options())
    return result, agent, store.runs["case-1"]


def _entries(trace: api.JsonValue) -> list[api.JsonValue]:
    assert isinstance(trace, list)
    return trace


def _status(entry: api.JsonValue) -> api.JsonValue:
    assert isinstance(entry, dict)
    return entry["status"]


def test_a_run_that_does_not_fail_asks_the_questions_the_tests_count_on(
    loaded: api.LoadedProcedure,
) -> None:
    result, agent, _file = _clean_run(loaded)
    assert (result.status, len(agent.asked)) == ("done", CALLS)


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resumed_run_has_the_result_and_the_state_of_one_that_did_not_fail(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    clean, _agent, clean_file = _clean_run(loaded)
    failing, store = Agent(fail_at=failing_question), Store()
    assert api.run(loaded, INPUTS, ports_for(failing, store), options()).status == "failed"
    stopped = deepcopy(store.runs["case-1"])
    resuming = Agent()

    resumed = api.resume(loaded, stopped, ports_for(resuming, store), options())

    assert (resumed.status, resumed.result) == ("done", clean.result)
    assert store.runs["case-1"]["state"] == clean_file["state"]
    assert store.runs["case-1"]["result"] == clean_file["result"]


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resume_asks_the_questions_the_failed_run_had_left_as_they_were(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    _clean, clean_agent, _file = _clean_run(loaded)
    failing, store = Agent(fail_at=failing_question), Store()
    api.run(loaded, INPUTS, ports_for(failing, store), options())
    resuming = Agent()

    api.resume(loaded, deepcopy(store.runs["case-1"]), ports_for(resuming, store), options())

    assert failing.asked[:failing_question] + resuming.asked == clean_agent.asked


@pytest.mark.parametrize("failing_question", range(CALLS))
def test_resumed_trace_is_the_one_that_did_not_fail_with_the_failed_entry_kept(
    loaded: api.LoadedProcedure, failing_question: int
) -> None:
    _clean, _agent, clean_file = _clean_run(loaded)
    failing, store = Agent(fail_at=failing_question), Store()
    api.run(loaded, INPUTS, ports_for(failing, store), options())

    api.resume(loaded, deepcopy(store.runs["case-1"]), ports_for(Agent(), store), options())

    trace = _entries(store.runs["case-1"]["trace"])
    assert [entry for entry in trace if _status(entry) == "ok"] == _entries(clean_file["trace"])
    assert [_status(entry) for entry in trace].count("failed") == 1
