"""The library facade: how it puts a run together, with in-memory ports."""

import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import pytest

from aipr import api
from aipr.adapters import SubprocessAgent, SystemClock

PROCEDURE = """\
Procedure polish "Improve a text twice."

Start "Input." {
  text: string "A text."
  Next_Step rounds
}

Loop rounds 2 Times {
  Task_Agent improve "Improve this text: {text}" {
    Read text
    Use references/style.md "The style."
    Produce better: string "The better text."
    Continue
  }

  Next_Step end
}

End "The output." {
  Read text
}
"""
DECIDING = """\
Procedure tone "Judge a message."

Start "Input." {
  message: string "A message."
  Next_Step classify
}

Decide classify "Judge the message." {
  Read message
  Answer_Questions {
    angry: true_or_false "Is the customer angry?"
  }
  Produce verdict
  Next_Step end
}

End "The output." {
  Read verdict
}
"""
JUDGED = '[steps.improve]\njudge = "judge-model"\ncriteria = "Polite."\n'
STYLE = (api.Reference(path="references/style.md", description="The style."),)


class Agent:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.requests: list[api.AgentRequest] = []

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        self.requests.append(request)
        position = min(len(self.requests), len(self.answers)) - 1
        return api.AgentReply(text=self.answers[position])


class NoScripts:
    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        raise AssertionError(script)

    def interpreter_version(self) -> tuple[int, ...]:
        raise AssertionError


class Store:
    def __init__(self) -> None:
        self.runs: dict[str, api.JsonObject] = {}

    def save(self, run_id: str, record: api.JsonObject) -> None:
        self.runs[run_id] = record


class StoppedClock:
    def now(self) -> datetime:
        return datetime(2026, 1, 2, tzinfo=UTC)

    def monotonic(self) -> float:
        return 0.0


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    target = tmp_path / "polish"
    (target / "references").mkdir(parents=True)
    (target / "references" / "style.md").write_text("Short.", encoding="utf-8")
    (target / "procedure.aip").write_text(PROCEDURE, encoding="utf-8")
    return target


def _run(
    folder: Path, agent: Agent, judge: Agent | None = None, *, record_times: bool = True
) -> tuple[api.RunResult, Store]:
    store = Store()
    ports = api.RunPorts(
        agent=agent,
        scripts=NoScripts(),
        store=store,
        clock=StoppedClock(),
        judge_for=(lambda _judge: judge) if judge is not None else None,
    )
    options = api.RunOptions(run_id="case-1", max_attempts=2, record_times=record_times)
    return api.run(api.load(folder), {"text": "Hello"}, ports, options), store


def test_each_question_names_the_run_the_step_the_attempt_the_pass_and_the_references(
    folder: Path,
) -> None:
    agent = Agent("nope", '{"better": "Hi"}')

    _run(folder, agent)

    asked = [(r.run_id, r.step, r.attempt, r.role, r.references) for r in agent.requests]
    assert asked == [("case-1", "improve", n, "agent", STYLE) for n in (1, 2, 1)]
    assert [r.passes for r in agent.requests] == [
        (api.LoopPosition(loop="rounds", number=n),) for n in (1, 1, 2)
    ]


def test_a_question_inside_nested_loops_lists_the_outer_pass_first(folder: Path) -> None:
    nested = PROCEDURE.replace(
        "Loop rounds 2 Times {", "Loop outer 2 Times {\n Loop rounds 1 Times {"
    )
    nested = nested.replace("  Next_Step end\n}\n\nEnd", "  Continue\n }\n Next_Step end\n}\n\nEnd")
    nested = nested.replace("Next_Step rounds", "Next_Step outer")
    (folder / "procedure.aip").write_text(nested, encoding="utf-8")
    agent = Agent('{"better": "Hi"}')

    _run(folder, agent)

    passes = [[(p.loop, p.number) for p in r.passes] for r in agent.requests]
    assert passes == [[("outer", 1), ("rounds", 1)], [("outer", 2), ("rounds", 1)]]


def test_the_judge_is_told_the_attempt_it_judges_and_gets_no_references(folder: Path) -> None:
    (folder / "aipr.toml").write_text(JUDGED, encoding="utf-8")
    judge = Agent('{"pass": false, "reason": "curt"}', '{"pass": true}')

    _run(folder, Agent('{"better": "Hi"}'), judge)

    asked = [(r.run_id, r.step, r.attempt, r.role, r.references) for r in judge.requests]
    assert asked == [("case-1", "improve", n, "judge", ()) for n in (1, 2, 1)]
    assert "Criteria: Polite." in judge.requests[0].prompt


def test_a_run_file_names_the_version_that_was_loaded(folder: Path) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'))

    loaded = api.load(folder)
    saved = store.runs["case-1"]
    assert (saved["bundle_id"], saved["config_id"]) == (loaded.bundle_id, loaded.config_id)


@pytest.mark.parametrize(
    ("record_times", "at"), [(True, "2026-01-02T00:00:00.000+00:00"), (False, None)]
)
def test_the_time_of_each_step_is_recorded_only_when_asked(
    folder: Path, record_times: bool, at: str | None
) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'), record_times=record_times)

    trace = store.runs["case-1"]["trace"]
    assert isinstance(trace, list)
    assert isinstance(trace[0], dict)
    assert trace[0].get("at") == at


def test_a_failed_run_tells_its_step_and_keeps_no_result(folder: Path) -> None:
    result, _store = _run(folder, Agent("nope"))

    assert (result.status, result.result) == ("failed", None)
    assert result.failure == api.RunFailure(
        code="invalid_output",
        message="rejected after 2 attempts: the answer is not a JSON object",
        step="improve",
    )


@pytest.mark.parametrize("attempts", [0, -1])
def test_fewer_than_one_attempt_is_refused_before_any_port_is_used(
    folder: Path, attempts: int
) -> None:
    agent = Agent('{"better": "Hi"}')
    store = Store()
    ports = api.RunPorts(
        agent=agent, scripts=NoScripts(), store=store, clock=StoppedClock(), judge_for=None
    )
    options = api.RunOptions(run_id="case-1", max_attempts=attempts)

    with pytest.raises(api.UsageError, match="max_attempts must be at least 1"):
        api.run(api.load(folder), {"text": "Hello"}, ports, options)

    assert (agent.requests, store.runs) == ([], {})


def test_a_judged_step_without_judge_for_is_refused_before_any_port_is_used(
    folder: Path,
) -> None:
    (folder / "aipr.toml").write_text(JUDGED, encoding="utf-8")
    agent = Agent('{"better": "Hi"}')
    store = Store()
    ports = api.RunPorts(agent=agent, scripts=NoScripts(), store=store, clock=StoppedClock())

    with pytest.raises(
        api.UsageError, match="step improve has a judge and the run has no judge_for"
    ):
        api.run(api.load(folder), {"text": "Hello"}, ports, api.RunOptions(run_id="case-1"))

    assert (agent.requests, store.runs) == ([], {})


def test_a_decide_step_without_decisions_is_refused_before_any_port_is_used(
    tmp_path: Path,
) -> None:
    target = tmp_path / "tone"
    target.mkdir()
    (target / "procedure.aip").write_text(DECIDING, encoding="utf-8")
    agent = Agent('{"better": "Hi"}')
    store = Store()
    ports = api.RunPorts(agent=agent, scripts=NoScripts(), store=store, clock=StoppedClock())

    with pytest.raises(api.UsageError, match="step classify is a decision"):
        api.run(api.load(target), {"message": "Hi"}, ports, api.RunOptions(run_id="case-1"))

    assert (agent.requests, store.runs) == ([], {})


def test_a_loaded_procedure_lists_the_inputs_start_declares(folder: Path) -> None:
    loaded = api.load(folder)

    assert loaded.inputs == (api.StartInput(name="text", type="string", description="A text."),)


def test_a_loaded_procedure_carries_its_warnings_as_data(tmp_path: Path) -> None:
    target = tmp_path / "tone"
    target.mkdir()
    (target / "procedure.aip").write_text(
        DECIDING.replace("  Read message\n", ""), encoding="utf-8"
    )

    loaded = api.load(target)

    assert [(w.severity, w.code, w.file, w.line) for w in loaded.warnings] == [
        ("warning", "decide_reads_nothing", "procedure.aip", 8)
    ]
    assert loaded.warnings[0].message == (
        "Decide classify has no Read, so the model judges nothing but its questions"
    )


def test_a_folder_without_warnings_loads_with_none(folder: Path) -> None:
    assert api.load(folder).warnings == ()


@pytest.mark.parametrize(
    ("root", "shown"),
    [
        (None, "{folder}/references/style.md"),
        ("", "references/style.md"),
        ("/r", "/r/references/style.md"),
    ],
)
def test_a_prompt_puts_the_reference_root_before_the_path_of_a_reference(
    folder: Path, root: str | None, shown: str
) -> None:
    agent = Agent('{"better": "Hi"}')
    ports = api.RunPorts(agent=agent, scripts=NoScripts(), store=Store(), clock=StoppedClock())
    options = api.RunOptions(run_id="case-1", reference_root=root)

    api.run(api.load(folder), {"text": "Hello"}, ports, options)

    assert f"- {shown.format(folder=folder.as_posix())}: The style." in agent.requests[0].prompt
    assert agent.requests[0].references == STYLE


def _export(loaded: api.LoadedProcedure, run_file: api.JsonObject) -> api.JsonObject:
    moment = datetime(2026, 1, 2, tzinfo=UTC)
    return api.aip_record(loaded, run_file, workdir="/work", created=moment, finished=moment)


def test_a_done_run_is_exported_with_its_bundle_target_and_workdir(folder: Path) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'))
    loaded = api.load(folder)

    record = _export(loaded, store.runs["case-1"])

    assert record["bundle_id"] == loaded.bundle_id
    assert record["target"] == str(folder.resolve())
    assert record["workdir"] == "/work"
    assert isinstance(record["run"], dict)
    assert record["run"]["status"] == "done"


def test_a_failed_run_is_exported_as_failed(folder: Path) -> None:
    _result, store = _run(folder, Agent("nope"))

    record = _export(api.load(folder), store.runs["case-1"])

    assert isinstance(record["run"], dict)
    assert record["run"]["status"] == "failed"


def test_exporting_leaves_the_run_file_as_it_was(folder: Path) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'))
    run_file = store.runs["case-1"]
    before = json.dumps(run_file)

    _export(api.load(folder), run_file)

    assert json.dumps(run_file) == before


@pytest.mark.parametrize("version", [{"bundle_id": "older"}, {"bundle_id": None}])
def test_a_run_of_another_bundle_is_refused_before_its_status_is_looked_at(
    folder: Path, version: api.JsonObject
) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'))
    run_file = {**store.runs["case-1"], **version, "status": "cancelled"}

    with pytest.raises(api.UsageError, match="run case-1 ran another bundle"):
        _export(api.load(folder), run_file)


@pytest.mark.parametrize("status", ["running", "cancelled"])
def test_a_run_that_is_neither_done_nor_failed_is_refused(folder: Path, status: str) -> None:
    _result, store = _run(folder, Agent('{"better": "Hi"}'))
    run_file = {**store.runs["case-1"], "status": status}

    with pytest.raises(api.UsageError, match=f"run case-1 is {status}: only a done or failed"):
        _export(api.load(folder), run_file)


def test_the_command_agent_sends_the_prompt_of_the_question() -> None:
    agent = SubprocessAgent(f"{sys.executable} -c 'print(input().upper())'")

    reply = agent.ask(api.AgentRequest(prompt="hi", run_id="r", step="s", attempt=1))

    assert reply.text.strip() == "HI"


def test_the_system_clock_gives_a_time_with_its_zone() -> None:
    assert SystemClock().now().tzinfo is UTC


class AnyPort:
    """Every port of a run in one object, which keeps the name of each call it gets."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def ask(self, _request: api.AgentRequest) -> api.AgentReply:
        self.calls.append("ask")
        return api.AgentReply(text="{}")

    def run(
        self, _script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        self.calls.append("run")
        return api.ScriptResult(ok=True, output="{}")

    def interpreter_version(self) -> tuple[int, ...]:
        self.calls.append("interpreter_version")
        return (3, 12, 0)

    def save(self, _run_id: str, _record: api.JsonObject) -> None:
        self.calls.append("save")

    def now(self) -> datetime:
        self.calls.append("now")
        return datetime(2026, 1, 2, tzinfo=UTC)

    def monotonic(self) -> float:
        self.calls.append("monotonic")
        return 0.0

    def notify(self, _event: api.RunEvent) -> None:
        self.calls.append("notify")

    def requested(self) -> bool:
        self.calls.append("requested")
        return False


@pytest.mark.parametrize("inputs", [{}, {"text": "x", "other": "y"}, {"text": 3}])
def test_bad_inputs_are_refused_before_any_port_is_called(
    folder: Path, inputs: api.JsonObject
) -> None:
    port = AnyPort()
    ports = api.RunPorts(
        agent=port, scripts=port, store=port, clock=port, observer=port, cancellation=port
    )

    with pytest.raises(api.UsageError):
        api.run(api.load(folder), inputs, ports, api.RunOptions(run_id="case-1"))

    assert port.calls == []
