"""What an example answers and what it says of a run file."""

import json
from typing import Literal

import pytest

from aipr.errors import AgentUnavailableError
from aipr.examples import EXAMPLES, Example
from aipr.model import JsonObject
from aipr.ports import AgentPort, AgentRequest

DONE = Example(name="ok", shows="", files={}, inputs={}, result={"a": 1})
FAILED = Example(name="bad", shows="", files={}, inputs={}, failure_message="it broke")


def _asked(agent: AgentPort, role: Literal["agent", "judge"]) -> object:
    request = AgentRequest(prompt="", run_id="r", step="write", attempt=1, role=role)
    return json.loads(agent.ask(request).text)


def test_agent_gives_each_role_its_own_answers_in_order() -> None:
    example = Example(
        name="e",
        shows="",
        files={},
        inputs={},
        replies={"write": ({"n": 1}, {"n": 2})},
        verdicts={"write": ({"pass": True},)},
    )
    agent = example.agent()
    assert _asked(agent, "agent") == {"n": 1}
    assert _asked(agent, "judge") == {"pass": True}
    assert _asked(agent, "agent") == {"n": 2}


def test_agent_with_no_answer_left_names_the_example_the_step_and_the_role() -> None:
    with pytest.raises(AgentUnavailableError) as raised:
        _asked(DONE.agent(), "judge")
    assert raised.value.cause == "the example ok has no answer left for write"
    assert raised.value.role == "judge"


def test_decision_port_answers_in_order_and_then_says_that_nothing_is_left() -> None:
    port = Example(
        name="e", shows="", files={}, inputs={}, decision_answers=({"q": 1},)
    ).decisions()
    first, second = port.post("u", {"model": "m"}), port.post("u", {"model": "m"})
    assert (first.status, json.loads(first.text)) == (
        200,
        {"model": "example", "answers": {"q": 1}},
    )
    assert (second.status, second.text) == (None, "the example e has no answer left for m at u")


@pytest.mark.parametrize(
    ("example", "run_file"),
    [
        (DONE, {"status": "done", "result": {"a": 1}}),
        (FAILED, {"status": "failed", "result": None, "failure": {"message": "it broke"}}),
    ],
)
def test_a_run_file_that_ended_as_it_had_to_has_no_problems(
    example: Example, run_file: JsonObject
) -> None:
    assert example.problems(run_file) == ()


def test_problems_say_what_the_run_file_has_and_what_it_had_to_have() -> None:
    run_file: JsonObject = {"status": "failed", "result": None, "failure": {"message": "no"}}
    assert DONE.problems(run_file) == (
        "the run is failed, not done",
        "the result is None, not {'a': 1}",
        "the failure is no, not None",
    )


def test_names_are_different() -> None:
    assert len({each.name for each in EXAMPLES}) == len(EXAMPLES)
