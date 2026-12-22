"""What each agent and judge call used is kept in the attempt log, rejected attempts included."""

from collections.abc import Sequence

import pytest

from aipr.errors import AgentUnavailableError, StepFailedError
from aipr.executors import AgentExecutor, usage_json
from aipr.model import Config, Field, JsonObject, JsonValue, Step, StepConfig
from aipr.ports import AgentReply, AgentRequest, ScriptResult, Usage

STEP = Step("s", "agent", produces=(Field("out", "string"),), next_step="end")
JUDGED = Config((("s", StepConfig(judge="judge", criteria="polite")),))
AGENT_USAGE = Usage(input_tokens=100, output_tokens=7, cost_usd=0.002)
JUDGE_USAGE = Usage(input_tokens=40)


class NoScripts:
    def run(
        self, _script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        return ScriptResult(ok=True, output="")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class Replies:
    """Answers in order, each with the usage it was given."""

    def __init__(self, *replies: AgentReply) -> None:
        self.replies = list(replies)

    def ask(self, _request: AgentRequest) -> AgentReply:
        return self.replies.pop(0)


class JudgeThatCannotStart:
    def ask(self, _request: AgentRequest) -> AgentReply:
        raise AgentUnavailableError("no such command", role="judge")


def _reply(text: str, usage: Usage | None) -> AgentReply:
    return AgentReply(text=text, usage=usage)


def _verdict(passed: bool, usage: Usage | None) -> AgentReply:
    return _reply(f'{{"pass": {str(passed).lower()}, "reason": "no"}}', usage)


def _log(agent: Replies, judge: Replies | JudgeThatCannotStart, attempts: int) -> list[JsonValue]:
    executor = AgentExecutor(agent, NoScripts(), JUDGED, attempts, lambda _name: judge)
    try:
        return executor(STEP, {}).attempt_log
    except StepFailedError as failure:
        return failure.attempt_log


def test_usage_json_has_the_five_keys_and_null_for_what_is_unknown() -> None:
    assert usage_json(Usage(input_tokens=3)) == {
        "input_tokens": 3,
        "output_tokens": None,
        "cache_read_input_tokens": None,
        "cache_creation_input_tokens": None,
        "cost_usd": None,
    }


def test_an_attempt_the_judge_rejected_keeps_its_usage_and_the_judges() -> None:
    agent = Replies(
        _reply('{"out": "rude"}', AGENT_USAGE),
        _reply('{"out": "kind"}', Usage(input_tokens=110)),
    )
    judge = Replies(_verdict(False, JUDGE_USAGE), _verdict(True, Usage(input_tokens=41)))

    log = _log(agent, judge, 2)

    assert log[0] == {
        "answer": {"out": "rude"},
        "rejection": "no",
        "gate": "judge",
        "usage": usage_json(AGENT_USAGE),
        "judge_usage": usage_json(JUDGE_USAGE),
    }
    assert log[1] == {
        "answer": {"out": "kind"},
        "rejection": None,
        "usage": usage_json(Usage(input_tokens=110)),
        "judge_usage": usage_json(Usage(input_tokens=41)),
    }


def test_an_attempt_whose_judge_did_not_start_keeps_usage_and_no_judge_usage() -> None:
    log = _log(Replies(_reply('{"out": "x"}', AGENT_USAGE)), JudgeThatCannotStart(), 2)

    assert log == [
        {
            "answer": {"out": "x"},
            "rejection": "the judge command did not run: no such command",
            "usage": usage_json(AGENT_USAGE),
        }
    ]


def test_calls_that_were_not_measured_leave_no_usage_key() -> None:
    log = _log(Replies(_reply('{"out": "x"}', None)), Replies(_verdict(True, None)), 1)

    assert log == [{"answer": {"out": "x"}, "rejection": None}]


def test_an_answer_that_is_no_json_object_keeps_its_usage() -> None:
    log = _log(Replies(_reply("sorry", AGENT_USAGE)), Replies(), 1)

    assert log == [
        {
            "answer": "sorry",
            "rejection": "the answer is not a JSON object",
            "gate": "type",
            "usage": usage_json(AGENT_USAGE),
        }
    ]


@pytest.mark.parametrize("cost", [None, 0.25])
def test_the_cost_of_a_call_is_kept_as_it_is(cost: float | None) -> None:
    assert usage_json(Usage(cost_usd=cost))["cost_usd"] == cost


def test_an_amount_of_a_port_that_is_no_amount_is_not_known() -> None:
    kept = usage_json(Usage(input_tokens=-1, output_tokens=0, cost_usd=float("nan")))

    assert (kept["input_tokens"], kept["output_tokens"], kept["cost_usd"]) == (None, 0, None)


def test_a_usage_that_says_nothing_leaves_no_usage_key() -> None:
    log = _log(Replies(_reply('{"reply": "ok"}', Usage())), Replies(_verdict(True, Usage())), 1)

    assert isinstance(log[0], dict)
    assert {"usage", "judge_usage"}.isdisjoint(log[0])
