"""Unit tests of an Until on the item of a list of collected values."""

import pytest

from aipr.errors import ProcedureError
from aipr.execution.runner import run_procedure
from aipr.language.parser import parse_procedure
from aipr.model import Config, JsonObject, Procedure
from aipr.validation.aggregations import validate_aggregation_bars
from aipr.validation.labels import validate_comparison_labels
from aipr.validation.until import validate_loop_until
from tests.unit.registries import IDENTITY, registry_for
from tests.unit.test_for_runner import FakeStore, NoScripts, ScriptedAgent

SOURCE = """Procedure triage "Judge, then work."

Start "Input." {
  tickets: list "The tickets."
  Next_Step each
}

For each Over tickets As ticket, At_Most 5, Collect COLLECTED Into verdicts {
  PRODUCER

  Next_Step again
}

For again Over SOURCE As one, At_Most 5 {
  Loop fix Until UNTIL, At_Most 2, Else_Exit {
    Task_Agent work "Work on it." {
      Read one
      Produce progress: string "What was done."
      Continue
    }

    Continue
  }

  Next_Step end
}

End "The verdicts." {
  Read verdicts
}
"""

DECIDE = """Decide judge "Judge this ticket." {
    Read ticket
    Answer_Questions {
      ready: true_or_false "Is the ticket ready?"
      tone: choice [calm, angry] "How does it sound?"
    }
    Produce verdict
    Continue
  }"""


def _agent(produce: str) -> str:
    return f"""Task_Agent judge "Judge {{ticket}}" {{
    Read ticket
    Produce {produce} "The verdict."
    Continue
  }}"""


def _procedure(
    until: str, producer: str = DECIDE, collected: str = "verdict", source: str = "verdicts"
) -> Procedure:
    text = SOURCE.replace("COLLECTED", collected).replace("PRODUCER", producer)
    return parse_procedure(text.replace("SOURCE", source).replace("UNTIL", until))


def _validate(procedure: Procedure) -> None:
    validate_loop_until(procedure)
    validate_aggregation_bars(procedure)
    validate_comparison_labels(procedure)


MOOD = _agent("mood: choice [calm, angry]")
FLAG = _agent("flag: true_or_false")


@pytest.mark.parametrize(
    "procedure",
    [
        pytest.param(_procedure("one.ready"), id="a question"),
        pytest.param(_procedure("one.ready With Probability_Above 0.8"), id="a barred question"),
        pytest.param(_procedure("one.tone == calm"), id="a compared choice question"),
        pytest.param(_procedure("one == calm", MOOD, "mood"), id="a compared choice"),
        pytest.param(_procedure("one", FLAG, "flag"), id="a true_or_false"),
        pytest.param(_procedure("one", collected="ghost"), id="left to the Collect"),
    ],
)
def test_until_on_an_answer_of_the_item_is_accepted(procedure: Procedure) -> None:
    _validate(procedure)


PLAIN = "condition_on_plain_value: {} is the Until of Loop fix but it is a plain value"


@pytest.mark.parametrize(
    ("procedure", "problem"),
    [
        pytest.param(
            _procedure("one.ready.value"), PLAIN.format("one.ready.value"), id="the value of one"
        ),
        pytest.param(
            _procedure("one.ready.confidence"),
            PLAIN.format("one.ready.confidence"),
            id="the confidence of one",
        ),
        pytest.param(_procedure("one"), PLAIN.format("one"), id="a whole decision"),
        pytest.param(
            _procedure("one", _agent("note: string"), "note"), PLAIN.format("one"), id="a string"
        ),
        pytest.param(
            _procedure("one", source="tickets"), PLAIN.format("one"), id="an item with no type"
        ),
        pytest.param(
            _procedure("one.closed"),
            "unknown_field: one has no question closed",
            id="a missing question",
        ),
        pytest.param(
            _procedure("one.tone"),
            "comparison_required: one.tone is a choice, so the Until of Loop fix",
            id="a choice question not compared",
        ),
        pytest.param(
            _procedure("one", MOOD, "mood"),
            "comparison_required: one is a choice, so the Until of Loop fix",
            id="a choice not compared",
        ),
        pytest.param(
            _procedure("one == furious", MOOD, "mood"),
            r"unknown_label: furious is not a label of one \(calm, angry\)",
            id="a label the choice lacks",
        ),
        pytest.param(
            _procedure("one.ready == maybe"),
            "unknown_label: one.ready is true_or_false and compares with true or false",
            id="a true_or_false compared with a word",
        ),
        pytest.param(
            _procedure("one With Probability_Above 0.8", FLAG, "flag"),
            "confidence_on_agent_answer: one is an agent's answer and has no probability",
            id="a bar on an agent's answer",
        ),
    ],
)
def test_until_on_the_item_is_judged_as_the_collected_key(
    procedure: Procedure, problem: str
) -> None:
    with pytest.raises(ProcedureError, match=rf"procedure\.aip:\d+: error {problem}"):
        _validate(procedure)


def test_until_on_the_item_looks_at_the_value_of_the_pass() -> None:
    agent = ScriptedAgent('{"flag": true}', '{"flag": false}', *['{"progress": "looked"}'] * 2)
    registry = registry_for(agent, NoScripts(), Config(), 1)
    inputs: JsonObject = {"tickets": ["a closed one", "an open one"]}
    procedure = _procedure("one", FLAG, "flag")
    result = run_procedure(procedure, inputs, registry, FakeStore(), IDENTITY)
    assert result.status == "done"
    assert [prompt.splitlines()[0] for prompt in agent.prompts].count("Step: work") == 2
