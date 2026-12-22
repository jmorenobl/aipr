"""Unit tests of how the runner walks a Loop node, with in-memory fakes of the ports."""

import json
from collections.abc import Sequence
from dataclasses import replace

import pytest

from aipr.executors import build_prompt
from aipr.model import Config, Field, JsonObject, JsonValue, Loop, LoopPass, Procedure, Step
from aipr.ports import ScriptResult
from aipr.runner import RunResult, run_procedure
from aipr.trace import format_entry
from tests.unit.registries import IDENTITY, failure_of, registry_for

CHECK = Step(
    "check",
    "agent",
    produces=(Field("passed", "true_or_false"),),
    next_step="fix",
    loop="revise",
)
FIX = Step("fix", "agent", produces=(Field("draft", "string"),), continues=True, loop="revise")
PUBLISH = Step(
    "publish",
    "script",
    script="publish.py",
    reads=("draft", "revise.iterations"),
    produces=(Field("url", "string"),),
    next_step="end",
)


def _procedure(at_most: int, else_exit: bool = False) -> Procedure:
    start = Step(
        "start",
        "start",
        produces=(Field("draft", "string"), Field("passed", "true_or_false")),
        next_step="revise",
    )
    loop = Loop("revise", "passed", at_most, else_exit, ("check", "fix"), "publish", 9, 5)
    return Procedure("p", (start, CHECK, FIX, PUBLISH, Step("end", "end", reads=("url",))), (loop,))


class ScriptedAgent:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answers.pop(0)


class PrintingScripts:
    def __init__(self) -> None:
        self.payloads: list[JsonObject] = []

    def run(
        self, _script: str, payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        self.payloads.append(payload)
        return ScriptResult(ok=True, output='{"url": "u"}')


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[JsonObject] = []

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.saved.append(record)


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def scripts() -> PrintingScripts:
    return PrintingScripts()


def _run(
    procedure: Procedure,
    agent: ScriptedAgent,
    scripts: PrintingScripts,
    store: FakeStore,
    passed: bool = False,
) -> RunResult:
    registry = registry_for(agent, scripts, Config(), 1)
    inputs: JsonObject = {"draft": "d0", "passed": passed}
    return run_procedure(procedure, inputs, registry, store, IDENTITY)


def _trace(store: FakeStore) -> list[str]:
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    return [format_entry(entry) for entry in trace if isinstance(entry, dict)]


def _times_procedure(count: int) -> Procedure:
    start = Step("start", "start", produces=(Field("draft", "string"),), next_step="again")
    body = replace(FIX, name="fix", reads=("draft",), loop="again")
    publish = replace(PUBLISH, reads=("draft", "again.iterations"))
    loop = Loop("again", "", count, False, ("fix",), "publish", 9, 5, "times")
    return Procedure("p", (start, body, publish, Step("end", "end", reads=("url",))), (loop,))


def test_times_loop_runs_exactly_n_passes_without_an_until_key(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    agent = ScriptedAgent('{"draft": "one"}', '{"draft": "two"}')
    registry = registry_for(agent, scripts, Config(), 1)
    result = run_procedure(_times_procedure(2), {"draft": "d0"}, registry, store, IDENTITY)
    assert (result.status, len(agent.prompts), scripts.payloads[0]["state"]) == (
        "done",
        2,
        {"draft": "two", "iterations": 2},
    )
    assert _trace(store)[-4:-1] == [
        "fix agent ok attempts=1 pass=2",
        "again loop ok iterations=2 reason=times",
        "publish script ok attempts=1",
    ]


def _over_procedure(at_most: int) -> Procedure:
    start = Step(
        "start",
        "start",
        produces=(Field("draft", "string"), Field("notes", "list")),
        next_step="again",
    )
    body = replace(FIX, name="fix", reads=("draft", "note"), loop="again", instruction="Do {note}")
    publish = replace(PUBLISH, reads=("draft", "again.iterations"))
    loop = Loop("again", "", at_most, False, ("fix",), "publish", 9, 5, "over", "notes", "note")
    return Procedure("p", (start, body, publish, Step("end", "end", reads=("url",))), (loop,))


def _run_over(
    procedure: Procedure, notes: JsonValue, agent: ScriptedAgent, store: FakeStore
) -> RunResult:
    registry = registry_for(agent, PrintingScripts(), Config(), 1)
    inputs: JsonObject = {"draft": "d0", "notes": notes}
    return run_procedure(procedure, inputs, registry, store, IDENTITY)


def test_over_loop_runs_one_pass_per_item_and_keeps_the_item_out_of_the_state(
    store: FakeStore,
) -> None:
    agent = ScriptedAgent('{"draft": "one"}', '{"draft": "two"}')
    result = _run_over(_over_procedure(3), ["a", "b"], agent, store)
    assert result.status == "done"
    assert "Do a" in agent.prompts[0]
    assert "pass 2 of 2" in agent.prompts[1]
    state = store.saved[-1]["state"]
    assert isinstance(state, dict)
    assert "note" not in state
    assert _trace(store)[-3] == "again loop ok iterations=2 reason=items"


def test_over_loop_with_an_empty_list_runs_no_pass(store: FakeStore) -> None:
    result = _run_over(_over_procedure(3), [], ScriptedAgent(), store)
    assert result.status == "done"
    assert "again loop ok iterations=0 reason=items" in _trace(store)


def test_over_loop_with_more_items_than_at_most_fails_without_a_pass(store: FakeStore) -> None:
    agent = ScriptedAgent()
    result = _run_over(_over_procedure(1), ["a", "b"], agent, store)
    assert (failure_of(result).loop, failure_of(result).message, agent.prompts) == (
        "again",
        "loop_cap: again has 2 items, At_Most 1",
        [],
    )
    assert _trace(store)[-1] == "again loop failed iterations=0 reason=cap"


def test_over_loop_over_something_that_is_not_a_list_fails(store: FakeStore) -> None:
    procedure = _over_procedure(3)
    start, *rest = procedure.steps
    outer = replace(procedure.loops[0], name="each")
    inner = replace(procedure.loops[0], items="note", item="part", parent="each")
    nested = replace(
        procedure, steps=(replace(start, next_step="each"), *rest), loops=(outer, inner)
    )
    result = _run_over(nested, ["nope"], ScriptedAgent(), store)
    assert (result.status, failure_of(result).loop, failure_of(result).code) == (
        "failed",
        "again",
        "invalid_input",
    )


def test_list_longer_than_the_cap_fails_with_the_cap_and_the_items(store: FakeStore) -> None:
    result = _run_over(_over_procedure(1), ["a", "b"], ScriptedAgent(), store)
    assert (failure_of(result).code, store.saved[-1]["failure"]) == (
        "loop_cap",
        {
            "code": "loop_cap",
            "step": None,
            "message": "loop_cap: again has 2 items, At_Most 1",
            "loop": "again",
            "cap": 1,
            "count": 2,
        },
    )


def test_key_that_already_holds_runs_no_pass(scripts: PrintingScripts, store: FakeStore) -> None:
    agent = ScriptedAgent()
    result = _run(_procedure(3), agent, scripts, store, passed=True)
    assert (result.status, agent.prompts, scripts.payloads[0]["state"]) == (
        "done",
        [],
        {"draft": "d0", "iterations": 0},
    )


def test_key_that_holds_in_the_body_skips_the_rest_of_the_pass(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    agent = ScriptedAgent('{"passed": true}')
    _run(_procedure(3), agent, scripts, store)
    assert (len(agent.prompts), scripts.payloads[0]["state"]) == (
        1,
        {"draft": "d0", "iterations": 1},
    )


def test_loop_keys_stay_out_of_the_state_of_the_run_file(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    _run(_procedure(3), ScriptedAgent('{"passed": true}'), scripts, store)
    assert store.saved[-1]["state"] == {"draft": "d0", "passed": {"value": True}, "url": "u"}


def test_body_step_reads_the_pass_bare_by_name_and_as_the_whole_loop(store: FakeStore) -> None:
    procedure = _times_procedure(2)
    start, body, *rest = procedure.steps
    reading = replace(body, reads=("index", "again"), instruction="Pass {again.index}.")
    agent = ScriptedAgent('{"draft": "one"}', '{"draft": "two"}')
    registry = registry_for(agent, PrintingScripts(), Config(), 1)
    run_procedure(
        replace(procedure, steps=(start, reading, *rest)),
        {"draft": "d0"},
        registry,
        store,
        IDENTITY,
    )
    assert agent.prompts[1].splitlines()[3:5] == [
        "Pass 1.",
        'State: {"again": {"index": 1}, "index": 1}',
    ]


def test_cap_without_the_key_failing_the_run_names_the_loop(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    agent = ScriptedAgent(*['{"passed": false}', '{"draft": "d"}'] * 2)
    result = _run(_procedure(2), agent, scripts, store)
    assert (failure_of(result).loop, failure_of(result).message) == (
        "revise",
        "loop_cap: revise ran 2 passes, At_Most 2, and passed never held",
    )


def test_cap_without_the_key_keeps_the_cap_and_the_passes_that_ran(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    agent = ScriptedAgent(*['{"passed": false}', '{"draft": "d"}'] * 2)
    result = _run(_procedure(2), agent, scripts, store)
    failure = store.saved[-1]["failure"]
    assert isinstance(failure, dict)
    assert (failure_of(result).code, failure["cap"], failure["count"]) == ("loop_cap", 2, 2)


def test_cap_with_else_exit_goes_on_to_the_exit(scripts: PrintingScripts, store: FakeStore) -> None:
    agent = ScriptedAgent(*['{"passed": false}', '{"draft": "d"}'] * 2)
    result = _run(_procedure(2, else_exit=True), agent, scripts, store)
    assert (result.status, _trace(store)[-3]) == ("done", "revise loop ok iterations=2 reason=cap")


def test_trace_marks_body_steps_with_their_pass(scripts: PrintingScripts, store: FakeStore) -> None:
    agent = ScriptedAgent('{"passed": false}', '{"draft": "d"}', '{"passed": true}')
    _run(_procedure(3), agent, scripts, store)
    assert _trace(store)[1:6] == [
        "check agent ok attempts=1 pass=1",
        "fix agent ok attempts=1 pass=1",
        "check agent ok attempts=1 pass=2",
        "revise loop ok iterations=2 reason=until",
        "publish script ok attempts=1",
    ]


def test_failed_body_step_writes_no_loop_line(scripts: PrintingScripts, store: FakeStore) -> None:
    result = _run(_procedure(3), ScriptedAgent("nonsense"), scripts, store)
    assert (failure_of(result).step, [line for line in _trace(store) if " loop " in line]) == (
        "check",
        [],
    )


def test_prompt_in_a_loop_names_the_pass() -> None:
    prompt = build_prompt(CHECK, {}, None, LoopPass("revise", 1, 3)).splitlines()
    assert prompt[:2] == ["Step: check", "Loop revise: pass 1 of 3"]


def test_prompt_on_the_last_pass_says_so() -> None:
    prompt = build_prompt(CHECK, {}, None, LoopPass("revise", 3, 3)).splitlines()
    assert prompt[2] == "This is the last pass: no pass follows it."


def test_prompt_in_nested_loops_names_each_loop_outermost_first() -> None:
    outer = LoopPass("outer", 2, 2)
    inner = LoopPass("inner", 1, 2, enclosing=(outer,))
    prompt = build_prompt(CHECK, {}, None, inner).splitlines()
    assert prompt[:4] == [
        "Step: check",
        "Loop outer: pass 2 of 2",
        "This is the last pass: no pass follows it.",
        "Loop inner: pass 1 of 2",
    ]


def test_prompt_outside_a_loop_has_no_loop_line() -> None:
    assert "Loop" not in build_prompt(CHECK, {}, None)


def test_loop_entry_of_the_run_file_is_a_plain_json_object(
    scripts: PrintingScripts, store: FakeStore
) -> None:
    _run(_procedure(3), ScriptedAgent('{"passed": true}'), scripts, store)
    entry = json.loads(json.dumps(store.saved[-1]["trace"]))[2]
    assert entry == {
        "step": "revise",
        "kind": "loop",
        "status": "ok",
        "iterations": 1,
        "reason": "until",
        "resolution": {
            "answer": "passed",
            "value": True,
            "holds": True,
            "probability": None,
            "barred": False,
        },
    }
