"""What api.resume takes, refuses and records, with in-memory ports."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from aipr import api
from tests.unit.resuming import (
    CALLS,
    INPUTS,
    Agent,
    CancelFrom,
    Store,
    options,
    ports_for,
    write_folder,
)

TOO_DEEP = 20_000
"""More levels than copying a value can go down, whatever stack the tests run on."""


class Observer:
    def __init__(self) -> None:
        self.events: list[api.RunEvent] = []

    def notify(self, event: api.RunEvent) -> None:
        self.events.append(event)


class Cancellation:
    """Never cancels, and counts how often it was asked."""

    def __init__(self) -> None:
        self.asked = 0

    def requested(self) -> bool:
        self.asked += 1
        return False


@pytest.fixture
def loaded(tmp_path: Path) -> api.LoadedProcedure:
    return api.load(write_folder(tmp_path))


def _failed(loaded: api.LoadedProcedure, question: int = 3) -> api.JsonObject:
    store = Store()
    api.run(loaded, INPUTS, ports_for(Agent(fail_at=question), store), options())
    return deepcopy(store.runs["case-1"])


def _cancelled(loaded: api.LoadedProcedure, asks: int) -> tuple[api.JsonObject, Agent]:
    agent, store = Agent(), Store()
    ports = ports_for(agent, store, CancelFrom(agent, asks))
    assert api.run(loaded, INPUTS, ports, options()).status == "cancelled"
    return deepcopy(store.runs["case-1"]), agent


def _resume(
    loaded: api.LoadedProcedure, run_file: api.JsonObject, agent: Agent | None = None
) -> tuple[api.RunResult, Agent, api.JsonObject]:
    resuming, store = Agent() if agent is None else agent, Store()
    result = api.resume(loaded, run_file, ports_for(resuming, store), options())
    return result, resuming, store.runs["case-1"]


def _refusal(loaded: api.LoadedProcedure, run_file: api.JsonObject) -> str:
    agent, store = Agent(), Store()
    with pytest.raises(api.UsageError) as caught:
        api.resume(loaded, run_file, ports_for(agent, store), options())
    assert (agent.asked, store.runs) == ([], {})
    return str(caught.value)


def _nested(levels: int) -> api.JsonValue:
    value: api.JsonValue = []
    for _ in range(levels):
        value = [value]
    return value


def _list(value: api.JsonValue) -> list[api.JsonValue]:
    assert isinstance(value, list)
    return value


def test_the_run_file_given_is_not_changed(loaded: api.LoadedProcedure) -> None:
    run_file = _failed(loaded)
    before = deepcopy(run_file)
    _resume(loaded, run_file)
    assert run_file == before


def test_a_failed_run_file_has_a_position_and_a_resumed_one_that_ends_has_none(
    loaded: api.LoadedProcedure,
) -> None:
    failed = _failed(loaded)
    _result, _agent, resumed = _resume(loaded, failed)
    assert ("position" in failed, "position" in resumed) == (True, False)


def test_a_run_file_nobody_resumed_has_no_resumes(loaded: api.LoadedProcedure) -> None:
    assert "resumes" not in _failed(loaded)


def test_a_resumed_run_says_what_it_was_resumed_from(loaded: api.LoadedProcedure) -> None:
    failed = _failed(loaded)
    _result, _agent, resumed = _resume(loaded, failed)
    assert resumed["resumes"] == [
        {
            "entries": len(_list(failed["trace"])),
            "status": "failed",
            "config_id": None,
            "failure": failed["failure"],
        }
    ]


def test_a_run_resumed_twice_says_both_resumes_it_went_through(loaded: api.LoadedProcedure) -> None:
    _result, _agent, again = _resume(loaded, _failed(loaded), Agent(fail_at=0))
    assert again["status"] == "failed"
    _result, _agent, ended = _resume(loaded, again)
    assert [entry["entries"] for entry in _list(ended["resumes"]) if isinstance(entry, dict)] == [
        len(_list(again["trace"])) - 1,
        len(_list(again["trace"])),
    ]


def test_a_run_cancelled_in_the_middle_is_resumed_where_it_stopped(
    loaded: api.LoadedProcedure,
) -> None:
    cancelled, first = _cancelled(loaded, 5)
    result, second, resumed = _resume(loaded, cancelled)
    _clean = Agent()
    api.run(loaded, INPUTS, ports_for(_clean, Store()), options())
    assert (result.status, first.asked + second.asked) == ("done", _clean.asked)
    assert [entry for entry in _list(resumed["resumes"]) if isinstance(entry, dict)] == [
        {"entries": len(_list(cancelled["trace"])), "status": "cancelled", "config_id": None}
    ]


def test_a_run_cancelled_before_start_is_resumed_at_start(loaded: api.LoadedProcedure) -> None:
    cancelled, _first = _cancelled(loaded, 0)
    result, agent, _resumed = _resume(loaded, cancelled)
    assert (result.status, len(agent.asked)) == ("done", CALLS)


def test_a_resume_cancelled_before_its_first_step_keeps_the_position(
    loaded: api.LoadedProcedure,
) -> None:
    failed = _failed(loaded)
    store, agent = Store(), Agent()
    ports = ports_for(agent, store, CancelFrom(agent, 0))
    result = api.resume(loaded, deepcopy(failed), ports, options())
    saved = store.runs["case-1"]
    assert (result.status, agent.asked, saved["status"], saved["position"]) == (
        "cancelled",
        [],
        "cancelled",
        failed["position"],
    )
    assert saved["trace"] == failed["trace"]


def test_a_cancelled_resume_can_be_resumed_again(loaded: api.LoadedProcedure) -> None:
    store, agent = Store(), Agent()
    api.resume(loaded, _failed(loaded), ports_for(agent, store, CancelFrom(agent, 0)), options())
    result, _agent, resumed = _resume(loaded, store.runs["case-1"])
    assert (result.status, len(_list(resumed["resumes"]))) == ("done", 2)


def test_the_run_file_of_another_run_is_refused(loaded: api.LoadedProcedure) -> None:
    refused = _refusal(loaded, {**_failed(loaded), "run_id": "case-2"})
    assert refused == "the run file is of run case-2, not case-1"


def test_a_run_of_another_bundle_is_refused(loaded: api.LoadedProcedure) -> None:
    refused = _refusal(loaded, {**_failed(loaded), "bundle_id": "other"})
    assert refused == "run case-1 ran another bundle: load the version it ran"


@pytest.mark.parametrize("status", ["running", "done"])
def test_a_run_that_is_not_failed_or_cancelled_is_refused(
    loaded: api.LoadedProcedure, status: str
) -> None:
    refused = _refusal(loaded, {**_failed(loaded), "status": status})
    assert refused == f"run case-1 is {status}: only a failed or cancelled run can be resumed"


def test_a_run_that_failed_at_a_loop_is_refused(loaded: api.LoadedProcedure) -> None:
    failure: api.JsonValue = {"code": "loop_cap", "step": None, "loop": "settle", "message": "x"}
    refused = _refusal(loaded, {**_failed(loaded), "failure": failure})
    assert refused == (
        "run case-1 failed at loop settle, not at a step: there is no step to run again"
    )


@pytest.mark.parametrize(
    "position", [None, "prep", {"step": "nowhere", "exited": [], "loops": []}], ids=str
)
def test_a_run_file_that_does_not_say_where_it_stopped_is_refused(
    loaded: api.LoadedProcedure, position: api.JsonValue
) -> None:
    refused = _refusal(loaded, {**_failed(loaded), "position": position})
    assert refused == "run case-1 cannot be resumed: its run file does not say where it stopped"


@pytest.mark.parametrize("key", ["state", "trace"])
def test_a_run_file_without_its_state_or_its_trace_is_refused(
    loaded: api.LoadedProcedure, key: str
) -> None:
    run_file = _failed(loaded)
    del run_file[key]
    assert "does not say where it stopped" in _refusal(loaded, run_file)


@pytest.mark.parametrize("key", ["state", "failure"])
def test_a_run_file_nested_too_deep_to_copy_is_refused(
    loaded: api.LoadedProcedure, key: str
) -> None:
    refused = _refusal(loaded, {**_failed(loaded), key: {"deep": _nested(TOO_DEEP)}})
    assert refused == "run case-1 cannot be resumed: its run file does not say where it stopped"


def test_a_position_nested_too_deep_to_copy_is_refused(loaded: api.LoadedProcedure) -> None:
    run_file = _failed(loaded)
    position = run_file["position"]
    assert isinstance(position, dict)
    each = _list(position["loops"])[0]
    assert isinstance(each, dict)
    _list(each["items"])[0] = _nested(TOO_DEEP)
    assert "does not say where it stopped" in _refusal(loaded, run_file)


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        ({}, "missing input: items"),
        ({"items": "a"}, "invalid input"),
        ({**INPUTS, "other": 1}, "unknown input: other"),
    ],
    ids=["missing", "mistyped", "unknown"],
)
def test_bad_inputs_of_a_run_cancelled_before_start_are_refused_with_no_port_called(
    loaded: api.LoadedProcedure, state: api.JsonObject, reason: str
) -> None:
    cancelled, _first = _cancelled(loaded, 0)
    agent, store, observer, cancellation = Agent(), Store(), Observer(), Cancellation()
    ports = replace(ports_for(agent, store), observer=observer, cancellation=cancellation)
    with pytest.raises(api.UsageError, match=reason):
        api.resume(loaded, {**cancelled, "state": state}, ports, options())
    assert (agent.asked, store.runs, observer.events, cancellation.asked) == ([], {}, [], 0)


def test_what_run_refuses_in_the_options_resume_refuses_first(loaded: api.LoadedProcedure) -> None:
    with pytest.raises(api.UsageError, match="max_attempts must be at least 1"):
        api.resume(
            loaded,
            {},
            ports_for(Agent(), Store()),
            api.RunOptions(run_id="case-1", max_attempts=0),
        )
