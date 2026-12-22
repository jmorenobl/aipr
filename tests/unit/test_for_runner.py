"""Unit tests of the For loop: parsing, validation and running it with in-memory fakes."""

from collections.abc import Sequence

import pytest

from aipr.errors import ProcedureError
from aipr.executors import build_prompt
from aipr.graph import loop_label, render_mermaid_graph, render_text_graph
from aipr.model import Config, JsonObject, LoopPass, Procedure, Step
from aipr.parser import parse_procedure
from aipr.ports import ScriptResult
from aipr.runner import RunResult, run_procedure
from aipr.validation.producers import validate_duplicate_producers
from aipr.validation.reads import validate_collect, validate_reads, validate_reads_available
from aipr.validation.until import validate_loop_until
from tests.unit.registries import IDENTITY, failure_of, registry_for

SOURCE = """Procedure batch "Reply."

Start "Input." {
  tickets: list "The tickets."
  Next_Step each
}

For each Over tickets As ticket, Collect reply Into replies, At_Most 3 {
  Task_Agent draft "Reply to {ticket}" {
    Read ticket
    Produce reply: string "The reply."
    Continue
  }

  Next_Step summarize
}

Task_Agent summarize "Summarize." {
  Read replies
  Produce summary: string "The summary."
  Next_Step end
}

End "Done." {
  Read summary, replies
}
"""


class ScriptedAgent:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answers.pop(0)


class NoScripts:
    def run(
        self, _script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        return ScriptResult(ok=True, output="{}")


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[JsonObject] = []

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.saved.append(record)


def _validate(procedure: Procedure) -> None:
    validate_loop_until(procedure)
    validate_collect(procedure)
    validate_duplicate_producers(procedure)
    validate_reads(procedure)
    validate_reads_available(procedure)


def _run(procedure: Procedure, tickets: list[str], agent: ScriptedAgent) -> RunResult:
    registry = registry_for(agent, NoScripts(), Config(), 1)
    return run_procedure(procedure, {"tickets": list(tickets)}, registry, FakeStore(), IDENTITY)


def test_for_header_is_parsed_with_collect_and_at_most_in_any_order() -> None:
    loop = parse_procedure(SOURCE).loops[0]
    assert (loop.form, loop.collect, loop.into, loop.at_most, loop.item) == (
        "for",
        "reply",
        "replies",
        3,
        "ticket",
    )


def test_for_each_alias_is_accepted() -> None:
    assert parse_procedure(SOURCE.replace("For each", "For_Each each")).loops[0].form == "for"


def test_for_without_at_most_is_missing_cap() -> None:
    text = SOURCE.replace(", At_Most 3", "")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error missing_cap"):
        parse_procedure(text)


def test_for_with_else_fail_is_a_syntax_error() -> None:
    text = SOURCE.replace("At_Most 3", "At_Most 3, Else_Fail")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error syntax_error"):
        parse_procedure(text)


def test_for_with_an_unknown_option_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error syntax_error"):
        parse_procedure(SOURCE.replace("At_Most 3", "At_Most 3, Fast"))


def test_valid_for_passes_every_check() -> None:
    _validate(parse_procedure(SOURCE))


def test_collect_of_a_key_no_body_step_produces_is_unknown_key() -> None:
    text = SOURCE.replace("Collect reply", "Collect other")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error unknown_key: other"):
        validate_collect(parse_procedure(text))


def test_reading_a_body_key_after_the_for_is_unavailable_key() -> None:
    text = SOURCE.replace("Read replies\n  Produce summary", "Read reply\n  Produce summary")
    procedure = parse_procedure(text)
    with pytest.raises(ProcedureError, match=r"procedure\.aip:19: error unavailable_key: reply"):
        validate_reads_available(procedure)


def test_end_reading_a_body_key_is_unavailable_key() -> None:
    text = SOURCE.replace("Read summary, replies", "Read summary, reply")
    with pytest.raises(ProcedureError, match="error unavailable_key: reply"):
        validate_reads_available(parse_procedure(text))


def test_reading_the_into_list_inside_the_body_is_unavailable_key() -> None:
    text = SOURCE.replace("    Read ticket\n", "    Read ticket, replies\n")
    procedure = parse_procedure(text)
    validate_reads(procedure)
    with pytest.raises(ProcedureError, match="error unavailable_key: replies"):
        validate_reads_available(procedure)


def test_into_list_produced_after_the_for_is_duplicate_producer_at_its_produce_line() -> None:
    text = SOURCE.replace("Produce summary: string", "Produce replies: string")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:20: error duplicate_producer"):
        validate_duplicate_producers(parse_procedure(text))


def test_into_list_named_like_a_start_input_is_duplicate_producer_at_the_header() -> None:
    text = SOURCE.replace("Into replies", "Into tickets")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error duplicate_producer"):
        validate_duplicate_producers(parse_procedure(text))


def test_for_collects_one_value_per_item_in_order_and_keeps_the_rest_out() -> None:
    agent = ScriptedAgent('{"reply": "ra"}', '{"reply": "rb"}', '{"summary": "s"}')
    store = FakeStore()
    registry = registry_for(agent, NoScripts(), Config(), 1)
    procedure = parse_procedure(SOURCE)
    result = run_procedure(procedure, {"tickets": ["a", "b"]}, registry, store, IDENTITY)
    assert result.status == "done"
    assert result.result == {"summary": "s", "replies": ["ra", "rb"]}
    state = store.saved[-1]["state"]
    assert state == {"tickets": ["a", "b"], "replies": ["ra", "rb"], "summary": "s"}


NESTED = """Procedure batch "Reply."

Start "Input." {
  tickets: list "The tickets."
  Next_Step group
}

For group Over tickets As part, At_Most 3 {
  For each Over part As ticket, At_Most 3 {
    Task_Agent draft "Reply to {ticket}" {
      Read ticket
      Produce reply: string "The reply."
      Continue
    }

    Continue
  }

  Next_Step end
}

End "Done." {
  Read tickets
}
"""


def test_for_over_the_item_of_the_for_around_it_runs_one_pass_per_element() -> None:
    agent = ScriptedAgent('{"reply": "a"}', '{"reply": "b"}', '{"reply": "c"}')
    registry = registry_for(agent, NoScripts(), Config(), 1)
    inputs: JsonObject = {"tickets": [["a", "b"], ["c"]]}
    result = run_procedure(parse_procedure(NESTED), inputs, registry, FakeStore(), IDENTITY)
    assert result.status == "done"
    assert len(agent.prompts) == 3


def test_for_collects_answer_keys_as_answer_objects() -> None:
    text = SOURCE.replace("reply: string", "reply: true_or_false")
    agent = ScriptedAgent('{"reply": true}', '{"reply": {"value": false}}', '{"summary": "s"}')
    result = _run(parse_procedure(text), ["a", "b"], agent)
    assert result.result["replies"] == [{"value": True}, {"value": False}]


def test_for_prompt_names_the_pass_and_never_the_last_one() -> None:
    agent = ScriptedAgent('{"reply": "ra"}', '{"reply": "rb"}', '{"summary": "s"}')
    _run(parse_procedure(SOURCE), ["a", "b"], agent)
    lines = agent.prompts[1].splitlines()
    assert lines[:2] == ["Step: draft", "For each: pass 2 of 2"]
    assert "This is the last pass: no pass follows it." not in agent.prompts[1]


def test_for_with_an_empty_list_collects_an_empty_list() -> None:
    agent = ScriptedAgent('{"summary": "s"}')
    result = _run(parse_procedure(SOURCE), [], agent)
    assert result.result == {"summary": "s", "replies": []}


def test_for_over_more_items_than_at_most_fails_before_any_pass() -> None:
    agent = ScriptedAgent()
    result = _run(parse_procedure(SOURCE), ["a", "b", "c", "d"], agent)
    assert (failure_of(result).loop, failure_of(result).message, agent.prompts) == (
        "each",
        "loop_cap: each has 4 items, At_Most 3",
        [],
    )


def test_pass_prompt_line_uses_the_for_word() -> None:
    prompt = build_prompt(Step("s", "agent"), {}, None, LoopPass("f", 1, 1, "For"))
    assert prompt.splitlines()[1] == "For f: pass 1 of 1"


def test_for_graph_uses_the_for_kind_and_the_collect_label() -> None:
    procedure = parse_procedure(SOURCE)
    label = "Over tickets As ticket, At_Most 3, Collect reply Into replies"
    assert loop_label(procedure.loops[0]) == label
    assert f"each [for] {label} -> draft, exit -> summarize" in render_text_graph(procedure)
    assert 'subgraph For_each ["For each"]' in render_mermaid_graph(procedure)
