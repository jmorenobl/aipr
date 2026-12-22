from collections.abc import Sequence
from dataclasses import replace

import pytest

from aipr.errors import StepFailedError, UsageError
from aipr.execution.executors import ScriptExecutor, execute_route, execute_start
from aipr.model import Field, JsonObject, Step
from aipr.ports import ScriptResult


class FakeScripts:
    def __init__(self, result: ScriptResult) -> None:
        self.result = result
        self.payloads: list[JsonObject] = []
        self.arguments: list[Sequence[str]] = []

    def run(self, _script: str, payload: JsonObject, arguments: Sequence[str] = ()) -> ScriptResult:
        self.payloads.append(payload)
        self.arguments.append(arguments)
        return self.result


ROUTE = Step(
    "by_tone", "route", reads=("tone",), branches=(("angry", "escalate"), ("calm", "reply"))
)
SCRIPT = Step(
    "escalate",
    "script",
    reads=("message",),
    produces=(Field("ticket_id", "integer"),),
    next_step="end",
    script="scripts/escalate.py",
)


START = Step(
    "start",
    "start",
    produces=(Field("title", "string"), Field("amount", "integer")),
    next_step="end",
)


def test_start_refuses_an_input_of_another_type() -> None:
    with pytest.raises(UsageError, match="invalid input: title: 5 is not of type string"):
        execute_start(START, {"title": 5, "amount": 2})


def test_start_names_the_first_mistyped_input_in_declaration_order() -> None:
    with pytest.raises(UsageError, match="invalid input: title"):
        execute_start(START, {"amount": "two", "title": 5})


def test_start_refuses_undeclared_inputs_in_given_order_before_any_type() -> None:
    with pytest.raises(UsageError, match=r"^unknown input: ticket, note$"):
        execute_start(START, {"title": 5, "ticket": "T-0", "amount": 2, "note": "rush"})


def test_start_refuses_an_answer_input_with_a_field_besides_its_value() -> None:
    start = Step("start", "start", produces=(Field("tone", "choice", ("calm",)),), next_step="end")

    with pytest.raises(UsageError, match=r"^invalid input: tone: unexpected field 'confidence'$"):
        execute_start(start, {"tone": {"value": "calm", "confidence": 0.9}})


def test_start_looks_at_every_type_before_any_extra_field() -> None:
    start = Step(
        "start",
        "start",
        produces=(Field("ok", "true_or_false"), Field("title", "string")),
        next_step="end",
    )

    with pytest.raises(UsageError, match="invalid input: title"):
        execute_start(start, {"ok": {"value": True, "noul": 0}, "title": 5})


def test_route_follows_the_branch_of_the_plain_value() -> None:
    assert execute_route(ROUTE, {"tone": "calm"}).next_step == "reply"


def test_route_follows_a_boolean_branch() -> None:
    step = Step("r", "route", reads=("ok",), branches=(("true", "a"), ("false", "b")))
    assert execute_route(step, {"ok": True}).next_step == "a"


def test_route_fails_when_no_branch_matches() -> None:
    with pytest.raises(StepFailedError):
        execute_route(ROUTE, {"tone": "furious"})


def test_script_keeps_only_the_produced_keys_and_sends_the_contract() -> None:
    scripts = FakeScripts(ScriptResult(ok=True, output='{"ticket_id": 7, "extra": 1}'))
    outcome = ScriptExecutor(scripts)(SCRIPT, {"message": "hi", "other": 2})
    assert outcome.updates == {"ticket_id": 7}
    assert scripts.payloads == [
        {"state": {"message": "hi"}, "assets": {}, "expects": {"ticket_id": "integer"}}
    ]


def test_script_outcome_records_the_script_and_its_stdin() -> None:
    scripts = FakeScripts(ScriptResult(ok=True, output='{"ticket_id": 7}'))
    outcome = ScriptExecutor(scripts)(SCRIPT, {"message": "hi"})
    assert outcome.extra == {"script": SCRIPT.script, "stdin": scripts.payloads[0]}


def test_script_gets_the_arguments_of_the_command_and_the_outcome_records_it() -> None:
    command = ("python", "scripts/escalate.py", "--times", "2")
    scripts = FakeScripts(ScriptResult(ok=True, output='{"ticket_id": 7}'))
    outcome = ScriptExecutor(scripts)(replace(SCRIPT, command=command), {"message": "hi"})
    assert scripts.arguments == [("--times", "2")]
    assert outcome.extra["command"] == list(command)


def test_script_fails_when_it_exits_with_an_error() -> None:
    with pytest.raises(StepFailedError):
        ScriptExecutor(FakeScripts(ScriptResult(ok=False, output="")))(SCRIPT, {})


@pytest.mark.parametrize(
    ("result", "reason"),
    [
        (
            ScriptResult(
                ok=False,
                output='{"ticket_id": 7}',
                exit_code=3,
                stderr="warming up\n  no reading \n\n",
            ),
            "scripts/escalate.py exited with code 3: no reading",
        ),
        (
            ScriptResult(ok=False, output="", exit_code=1, stderr=" \n"),
            "scripts/escalate.py exited with code 1",
        ),
        (
            ScriptResult(
                ok=False, output="scripts/escalate.py did not run: no such file", exit_code=-1
            ),
            "scripts/escalate.py did not run: no such file",
        ),
        (
            ScriptResult(ok=True, output="seven", exit_code=0, stderr="slow today\n"),
            "scripts/escalate.py did not print a JSON object",
        ),
    ],
    ids=["last_stderr_line", "silent_exit", "never_exited", "no_object"],
)
def test_a_script_failure_says_how_the_script_ended(result: ScriptResult, reason: str) -> None:
    with pytest.raises(StepFailedError) as failure:
        ScriptExecutor(FakeScripts(result))(SCRIPT, {})
    assert (failure.value.code, failure.value.reason) == ("script_failed", reason)


@pytest.mark.parametrize(
    ("seconds", "written"), [(60, "60"), (0.2, "0.2")], ids=["whole", "fraction"]
)
def test_a_script_past_its_time_fails_with_timeout(seconds: float, written: str) -> None:
    scripts = FakeScripts(ScriptResult(ok=False, output="", exit_code=-1, timed_out=seconds))

    with pytest.raises(StepFailedError) as failure:
        ScriptExecutor(scripts)(SCRIPT, {})

    error = failure.value
    assert (error.code, error.reason, error.details, error.attempts) == (
        "timeout",
        f"scripts/escalate.py did not finish in {written} seconds",
        {"script": "scripts/escalate.py", "seconds": seconds},
        1,
    )


def test_script_fails_when_a_value_has_the_wrong_type() -> None:
    with pytest.raises(StepFailedError, match="ticket_id: 'x' is not of type integer"):
        ScriptExecutor(FakeScripts(ScriptResult(ok=True, output='{"ticket_id": "x"}')))(SCRIPT, {})


def test_script_fails_when_a_produced_key_is_missing() -> None:
    with pytest.raises(StepFailedError):
        ScriptExecutor(FakeScripts(ScriptResult(ok=True, output="{}")))(SCRIPT, {})


@pytest.mark.parametrize(
    "result",
    [
        ScriptResult(ok=False, output=""),
        ScriptResult(ok=True, output="{}"),
        ScriptResult(ok=True, output='{"ticket_id": "x"}'),
    ],
    ids=["script_failed", "missing_key", "wrong_type"],
)
def test_a_script_that_ran_and_failed_counts_one_attempt(result: ScriptResult) -> None:
    with pytest.raises(StepFailedError) as failure:
        ScriptExecutor(FakeScripts(result))(SCRIPT, {})
    assert failure.value.attempts == 1


def test_script_keeps_an_object_that_has_a_value_key() -> None:
    step = replace(SCRIPT, produces=(Field("measure", "object"),))
    printed = '{"measure": {"value": 3, "unit": "kg"}}'
    outcome = ScriptExecutor(FakeScripts(ScriptResult(ok=True, output=printed)))(step, {})
    assert outcome.updates == {"measure": {"value": 3, "unit": "kg"}}


def test_script_output_shaped_like_an_agent_envelope_is_the_object_it_printed() -> None:
    step = replace(SCRIPT, produces=(Field("type", "string"), Field("result", "string")))
    printed = '{"type": "result", "result": "done"}'
    outcome = ScriptExecutor(FakeScripts(ScriptResult(ok=True, output=printed)))(step, {})
    assert outcome.updates == {"type": "result", "result": "done"}
