"""What api.resume takes, refuses and records, with in-memory ports."""

from collections.abc import Iterator
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from aipr import api
from tests.unit.registries import Observer, Store, nested
from tests.unit.resuming import (
    CALLS,
    INPUTS,
    Agent,
    CancelFrom,
    as_list,
    options,
    ports_for,
    resume_nested,
    run_nested,
    write_folder,
)

TOO_DEEP = 20_000
"""More levels than copying a value can go down, whatever stack the tests run on."""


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


def _failed(loaded: api.LoadedProcedure) -> api.JsonObject:
    """The run file of a run that failed in the first pass of its For."""
    return run_nested(loaded, fail_at=3).run_file


def _refusal(loaded: api.LoadedProcedure, run_file: api.JsonObject) -> str:
    agent, store = Agent(), Store()
    with pytest.raises(api.UsageError) as caught:
        api.resume(loaded, run_file, ports_for(agent, store), options())
    assert (agent.asked, store.runs) == ([], {})
    return str(caught.value)


def _containers(value: api.JsonValue) -> Iterator[int]:
    """The identity of every object and list in a value, itself included."""
    if isinstance(value, dict | list):
        yield id(value)
        for held in value.values() if isinstance(value, dict) else value:
            yield from _containers(held)


def test_the_run_file_given_is_not_changed(loaded: api.LoadedProcedure) -> None:
    run_file = _failed(loaded)
    before = deepcopy(run_file)
    resume_nested(loaded, run_file)
    assert run_file == before


def test_a_resumed_run_shares_nothing_with_the_run_file_given(loaded: api.LoadedProcedure) -> None:
    run_file = _failed(loaded)
    store, agent = Store(), Agent()
    api.resume(loaded, run_file, ports_for(agent, store, CancelFrom(agent, 0)), options())
    saved = store.runs["case-1"]
    assert saved["position"] == run_file["position"]
    assert set(_containers(saved)).isdisjoint(_containers(run_file))


def test_a_failed_run_file_has_a_position_and_a_resumed_one_that_ends_has_none(
    loaded: api.LoadedProcedure,
) -> None:
    failed = _failed(loaded)
    resumed = resume_nested(loaded, failed).run_file
    assert ("position" in failed, "position" in resumed) == (True, False)


def test_a_run_file_nobody_resumed_has_no_resumes(loaded: api.LoadedProcedure) -> None:
    assert "resumes" not in _failed(loaded)


def test_a_resumed_run_says_what_it_was_resumed_from(loaded: api.LoadedProcedure) -> None:
    failed = _failed(loaded)
    assert resume_nested(loaded, failed).run_file["resumes"] == [
        {
            "entries": len(as_list(failed["trace"])),
            "status": "failed",
            "config_id": None,
            "failure": failed["failure"],
        }
    ]


def test_a_run_resumed_twice_says_both_resumes_it_went_through(loaded: api.LoadedProcedure) -> None:
    again = resume_nested(loaded, _failed(loaded), fail_at=0).run_file
    assert again["status"] == "failed"
    ended = resume_nested(loaded, again).run_file
    assert [entry["entries"] for entry in as_list(ended["resumes"]) if isinstance(entry, dict)] == [
        len(as_list(again["trace"])) - 1,
        len(as_list(again["trace"])),
    ]


def test_a_run_cancelled_in_the_middle_is_resumed_where_it_stopped(
    loaded: api.LoadedProcedure,
) -> None:
    cancelled = run_nested(loaded, cancel_at=5)
    assert cancelled.result.status == "cancelled"
    resumed = resume_nested(loaded, cancelled.run_file)
    assert resumed.result.status == "done"
    assert cancelled.asked + resumed.asked == run_nested(loaded).asked
    assert resumed.run_file["resumes"] == [
        {
            "entries": len(as_list(cancelled.run_file["trace"])),
            "status": "cancelled",
            "config_id": None,
        }
    ]


def test_a_run_cancelled_before_start_is_resumed_at_start(loaded: api.LoadedProcedure) -> None:
    resumed = resume_nested(loaded, run_nested(loaded, cancel_at=0).run_file)
    assert (resumed.result.status, len(resumed.asked)) == ("done", CALLS)


def test_a_resume_cancelled_before_its_first_step_keeps_the_position(
    loaded: api.LoadedProcedure,
) -> None:
    failed = _failed(loaded)
    cancelled = resume_nested(loaded, failed, cancel_at=0)
    assert (cancelled.result.status, cancelled.asked) == ("cancelled", [])
    assert cancelled.run_file["status"] == "cancelled"
    assert cancelled.run_file["position"] == failed["position"]
    assert cancelled.run_file["trace"] == failed["trace"]


def test_a_cancelled_resume_can_be_resumed_again(loaded: api.LoadedProcedure) -> None:
    cancelled = resume_nested(loaded, _failed(loaded), cancel_at=0)
    resumed = resume_nested(loaded, cancelled.run_file)
    assert (resumed.result.status, len(as_list(resumed.run_file["resumes"]))) == ("done", 2)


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
    assert refused.startswith(
        f"run case-1 is {status}: only a failed or cancelled run can be resumed"
    )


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
    refused = _refusal(loaded, {**_failed(loaded), key: {"deep": nested(TOO_DEEP)}})
    assert refused == "run case-1 cannot be resumed: its run file does not say where it stopped"


def test_a_position_nested_too_deep_to_copy_is_refused(loaded: api.LoadedProcedure) -> None:
    run_file = _failed(loaded)
    position = run_file["position"]
    assert isinstance(position, dict)
    each = as_list(position["loops"])[0]
    assert isinstance(each, dict)
    as_list(each["items"])[0] = nested(TOO_DEEP)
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
    cancelled = run_nested(loaded, cancel_at=0).run_file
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
