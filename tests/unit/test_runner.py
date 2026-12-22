"""Unit tests of the executors and the runner, with in-memory fakes of the ports."""

from collections.abc import Callable, Sequence
from dataclasses import replace

import pytest

from aipr.errors import StepFailedError, UsageError
from aipr.execution.agent_step import build_prompt
from aipr.execution.executors import execute_end, execute_start
from aipr.execution.runner import Clocks, RunIdentity, RunResult, run_procedure
from aipr.jsonio import parse_agent_answer, parse_object
from aipr.model import Config, Field, JsonObject, JsonValue, Procedure, Step, StepConfig
from aipr.ports import ScriptResult
from aipr.runs.version import RunVersion
from tests.unit.registries import IDENTITY, VERSION, failure_of, registry_for

START = Step("start", "start", produces=(Field("text", "string"),), next_step="summarise")
SUMMARISE = Step(
    "summarise",
    "agent",
    instruction="Summarise: {text}",
    reads=("text",),
    produces=(Field("summary", "string", "The summary."),),
    next_step="end",
)
END = Step("end", "end", reads=("summary",))
PROCEDURE = Procedure("summary", (START, SUMMARISE, END))


class FakeAgent:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answers[min(len(self.prompts), len(self.answers)) - 1]


class FakeScripts:
    def __init__(self, ok: bool = True, output: str = "") -> None:
        self.result = ScriptResult(ok=ok, output=output)
        self.calls: list[tuple[str, JsonObject]] = []

    def run(self, script: str, payload: JsonObject, _arguments: Sequence[str] = ()) -> ScriptResult:
        self.calls.append((script, payload))
        return self.result


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[JsonObject] = []
        self.ids: list[str] = []

    def save(self, run_id: str, record: JsonObject) -> None:
        self.ids.append(run_id)
        self.saved.append(record)


def _run(
    agent: FakeAgent,
    scripts: FakeScripts,
    store: FakeStore,
    attempts: int = 3,
    identity: RunIdentity = IDENTITY,
) -> RunResult:
    config = Config((("summarise", StepConfig(checks=("short.py",))),))
    registry = registry_for(agent, scripts, config, attempts)
    return run_procedure(PROCEDURE, {"text": "hi"}, registry, store, identity)


def test_run_ends_with_the_keys_the_end_step_reads() -> None:
    result = _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), FakeStore())
    assert (result.status, result.result) == ("done", {"summary": "ok"})


def test_run_file_is_written_after_every_step() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), store)
    assert (len(store.saved), set(store.ids)) == (3, {"r1"})


def _versions(store: FakeStore) -> list[tuple[JsonValue, JsonValue]]:
    return [(saved["bundle_id"], saved["config_id"]) for saved in store.saved]


def test_every_save_of_a_run_names_its_bundle_and_config() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), store)
    assert _versions(store) == [(VERSION.bundle_id, VERSION.config_id)] * 3


def test_every_save_of_a_failed_run_names_its_bundle_and_config() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "long"}'), FakeScripts(ok=False, output="too long"), store)
    assert (store.saved[-1]["status"], set(_versions(store))) == (
        "failed",
        {(VERSION.bundle_id, VERSION.config_id)},
    )


def test_run_file_keeps_a_missing_config_as_null() -> None:
    store = FakeStore()
    identity = RunIdentity("r1", RunVersion("a" * 64, None))
    _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), store, identity=identity)
    assert _versions(store)[0] == ("a" * 64, None)


def test_bundle_and_config_come_right_after_the_run_id() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), store)
    assert list(store.saved[0])[1:4] == ["run_id", "bundle_id", "config_id"]


def test_every_save_of_a_run_starts_with_the_format_version() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "ok"}'), FakeScripts(), store)
    assert [(next(iter(saved)), saved["format_version"]) for saved in store.saved] == [
        ("format_version", 1)
    ] * 3


def test_every_save_of_a_failed_run_starts_with_the_format_version() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "long"}'), FakeScripts(ok=False, output="too long"), store)
    assert {(next(iter(saved)), saved["format_version"]) for saved in store.saved} == {
        ("format_version", 1)
    }


def _trace_with_stamp(stamp: Callable[[], str] | None) -> list[JsonValue]:
    store = FakeStore()
    registry = registry_for(FakeAgent('{"summary": "ok"}'), FakeScripts(), Config(()), 3)
    run_procedure(PROCEDURE, {"text": "hi"}, registry, store, IDENTITY, Clocks(stamp))
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    return trace


def test_each_ok_step_is_stamped_when_the_run_is_recorded() -> None:
    ticks = iter(["t1", "t2", "t3"])
    trace = _trace_with_stamp(lambda: next(ticks))
    assert [entry["at"] for entry in trace if isinstance(entry, dict)] == ["t1", "t2", "t3"]


def test_steps_are_not_stamped_without_a_clock() -> None:
    trace = _trace_with_stamp(None)
    assert all(isinstance(entry, dict) and "at" not in entry for entry in trace)


def test_agent_is_asked_once_when_the_answer_passes() -> None:
    agent = FakeAgent('{"summary": "ok"}')
    _run(agent, FakeScripts(), FakeStore())
    assert len(agent.prompts) == 1


def test_failed_check_sends_its_reason_back_to_the_agent() -> None:
    agent = FakeAgent('{"summary": "long"}', '{"summary": "ok"}')
    scripts = FakeScripts(ok=False, output="too long")
    _run(agent, scripts, FakeStore(), attempts=2)
    assert "rejected: too long" in agent.prompts[1]


def test_run_fails_after_the_last_attempt() -> None:
    agent = FakeAgent('{"summary": "long"}')
    result = _run(agent, FakeScripts(ok=False, output="too long"), FakeStore())
    assert (result.status, failure_of(result).step, len(agent.prompts)) == (
        "failed",
        "summarise",
        3,
    )


def test_failed_step_keeps_every_attempt_in_the_run_file() -> None:
    store = FakeStore()
    _run(FakeAgent('{"summary": "long"}'), FakeScripts(ok=False, output="too long"), store)
    attempt = {"answer": {"summary": "long"}, "rejection": "too long", "gate": "check"}
    failed = {
        "step": "summarise",
        "kind": "agent",
        "status": "failed",
        "attempts": 3,
        "log": [attempt, attempt, attempt],
    }
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    assert trace[-1] == failed


def test_failed_script_step_is_traced_as_run_once() -> None:
    weigh = Step(
        "weigh",
        "script",
        produces=(Field("grams", "float"),),
        next_step="end",
        script="scripts/scale.py",
    )
    procedure = Procedure("parcel", (replace(START, next_step="weigh"), weigh, END))
    scripts = FakeScripts(output='{"grams": "heavy"}')
    registry = registry_for(FakeAgent(), scripts, Config(()), 3)
    store = FakeStore()
    run_procedure(procedure, {"text": "hi"}, registry, store, IDENTITY)
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    assert trace[-1] == {"step": "weigh", "kind": "script", "status": "failed", "attempts": 1}


def test_answer_that_is_not_json_is_a_rejected_attempt() -> None:
    agent = FakeAgent("no json", '{"summary": "ok"}')
    result = _run(agent, FakeScripts(), FakeStore())
    assert (result.status, len(agent.prompts)) == ("done", 2)


def test_step_config_attempts_override_the_default() -> None:
    config = Config((("summarise", StepConfig(max_attempts=1)),))
    agent = FakeAgent("no json")
    registry = registry_for(agent, FakeScripts(), config, 5)
    result = run_procedure(PROCEDURE, {"text": "hi"}, registry, FakeStore(), IDENTITY)
    assert (result.status, len(agent.prompts)) == ("failed", 1)


def test_prompt_names_the_step_and_fills_interpolations() -> None:
    prompt = build_prompt(SUMMARISE, {"text": "hi"}, None)
    assert "Step: summarise" in prompt
    assert "Summarise: hi" in prompt


def test_prompt_lists_labels_to_produce() -> None:
    step = Step("s", "agent", produces=(Field("tone", "choice", labels=("a", "b")),))
    assert "one of ['a', 'b']" in build_prompt(step, {}, None)


def test_start_refuses_a_missing_input() -> None:
    with pytest.raises(UsageError, match="text"):
        execute_start(START, {})


def test_start_goes_to_the_next_step() -> None:
    assert execute_start(START, {"text": "x"}).next_step == "summarise"


@pytest.mark.parametrize(
    ("declared", "given", "kept"),
    [
        ("true_or_false", True, {"value": True}),
        ("choice", "a", {"value": "a"}),
        ("score", {"value": "low"}, {"value": "low"}),
    ],
)
def test_start_keeps_an_answer_input_as_an_answer_object(
    declared: str, given: JsonValue, kept: JsonObject
) -> None:
    start = Step("start", "start", produces=(Field("key", declared),), next_step="end")
    assert execute_start(start, {"key": given}).updates == {"key": kept}


def _start_entry_of_a_run_with_an_answer_input() -> JsonValue:
    start = Step("start", "start", produces=(Field("ok", "true_or_false"),), next_step="end")
    store = FakeStore()
    registry = registry_for(FakeAgent(), FakeScripts(), Config(()), 1)
    procedure = Procedure("p", (start, Step("end", "end")))
    run_procedure(procedure, {"ok": True}, registry, store, IDENTITY)
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    return trace[0]


def test_trace_input_of_start_is_what_it_kept() -> None:
    entry = _start_entry_of_a_run_with_an_answer_input()
    assert isinstance(entry, dict)
    assert entry["input"] == {"ok": {"value": True}}


def test_trace_result_of_start_is_empty() -> None:
    entry = _start_entry_of_a_run_with_an_answer_input()
    assert isinstance(entry, dict)
    assert entry["result"] == {}


def test_end_returns_only_the_keys_it_reads() -> None:
    assert execute_end(END, {"summary": "s", "text": "t"}).result == {"summary": "s"}


def test_failure_carries_the_step_name() -> None:
    assert StepFailedError("a", "why").step == "a"


def test_checks_receive_the_agent_output() -> None:
    scripts = FakeScripts()
    _run(FakeAgent('{"summary": "ok"}'), scripts, FakeStore())
    assert [(script, payload["output"]) for script, payload in scripts.calls] == [
        ("short.py", {"summary": "ok"})
    ]


def test_step_reads_an_aggregation_under_its_own_name() -> None:
    first = Step("first", "start", produces=(Field("summary", "object"),), next_step="pick")
    pick = Step(
        "pick",
        "route",
        reads=("summary.ok",),
        branches=(("true", "end"), ("false", "end")),
    )
    end = Step("end", "end", reads=("summary",))
    registry = registry_for(FakeAgent(), FakeScripts(), Config(()), 1)
    result = run_procedure(
        Procedure("p", (first, pick, end)),
        {"summary": {"ok": True}},
        registry,
        FakeStore(),
        IDENTITY,
    )
    assert (result.status, result.result) == ("done", {"summary": {"ok": True}})


def test_end_reads_a_deep_path_under_its_last_word() -> None:
    first = Step("first", "start", produces=(Field("decision", "object"),), next_step="done")
    end = Step("done", "end", reads=("decision.tone.value",))
    registry = registry_for(FakeAgent(), FakeScripts(), Config(()), 1)
    state = {"decision": {"tone": {"value": "angry", "confidence": 0.9}}}
    result = run_procedure(Procedure("p", (first, end)), state, registry, FakeStore(), IDENTITY)
    assert result.result == {"value": "angry"}


def test_parse_object_rejects_non_objects() -> None:
    assert parse_object("[1]") is None


def test_agent_answer_unwraps_the_claude_envelope() -> None:
    text = '{"type": "result", "result": "{\\"a\\": 1}"}'
    assert parse_agent_answer(text) == {"a": 1}


def test_agent_answer_that_is_not_json_is_none() -> None:
    assert parse_agent_answer("hello") is None
