import json

import pytest

from aipr.adapters.processes import PromptAgent
from aipr.envelope import usage_of
from aipr.ports import AgentRequest, Usage


def _envelope(**changes: object) -> str:
    envelope = {
        "type": "result",
        "result": "{}",
        "total_cost_usd": 0.25,
        "usage": {
            "input_tokens": 100,
            "output_tokens": 10,
            "cache_read_input_tokens": 50,
            "cache_creation_input_tokens": 5,
        },
    } | changes
    return json.dumps(envelope)


class Printing:
    def __init__(self, text: str) -> None:
        self.text = text

    def ask(self, _prompt: str) -> str:
        return self.text


def test_the_usage_of_an_envelope_has_its_tokens_and_its_cost() -> None:
    assert usage_of(_envelope()) == Usage(
        input_tokens=100,
        output_tokens=10,
        cache_read_input_tokens=50,
        cache_creation_input_tokens=5,
        cost_usd=0.25,
    )


def test_an_envelope_without_a_numeric_cost_has_usage_with_an_unknown_cost() -> None:
    assert usage_of(_envelope(total_cost_usd="free")) == Usage(
        input_tokens=100,
        output_tokens=10,
        cache_read_input_tokens=50,
        cache_creation_input_tokens=5,
        cost_usd=None,
    )


def test_a_missing_token_count_is_not_known() -> None:
    assert usage_of(_envelope(usage={"input_tokens": 3})) == Usage(input_tokens=3, cost_usd=0.25)


@pytest.mark.parametrize("count", [-1, None, 3.0, True])
def test_a_token_count_that_is_no_whole_number_from_zero_is_not_known(count: object) -> None:
    usage = usage_of(_envelope(usage={"input_tokens": count, "output_tokens": 0}))

    assert usage == Usage(output_tokens=0, cost_usd=0.25)


def test_an_envelope_that_measures_nothing_has_no_usage() -> None:
    assert usage_of(_envelope(usage={}, total_cost_usd=-1)) is None


@pytest.mark.parametrize(
    "text",
    [
        "plain",
        "[]",
        '{"out": "x"}',
        _envelope(type="other"),
        _envelope(usage=[]),
        '{"type": "result"}',
    ],
)
def test_text_that_is_no_envelope_with_usage_has_none(text: str) -> None:
    assert usage_of(text) is None


def test_the_agent_of_a_run_reads_the_usage_of_what_its_prompt_port_returns() -> None:
    request = AgentRequest(prompt="p", run_id="r", step="s", attempt=1)

    reply = PromptAgent(Printing(_envelope())).ask(request)

    assert reply.text == _envelope()
    assert reply.usage == usage_of(_envelope())


def test_the_agent_of_a_run_has_no_usage_for_a_plain_answer() -> None:
    request = AgentRequest(prompt="p", run_id="r", step="s", attempt=1)

    assert PromptAgent(Printing('{"out": "x"}')).ask(request).usage is None
