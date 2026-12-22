"""What docs/api.md promises about a run: its events, its cancellation, its times, its graph."""

import copy
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest

from aipr import api

ONE_STEP = """\
Task_Agent improve "Improve {text}." {
  Read text
  Produce better: string "The better text."
  THEN
}
"""
TWO_STEPS = """\
Task_Agent draft "Draft from {text}." {
  Read text
  Produce rough: string "A draft."
  Next_Step polish
}

Task_Agent polish "Polish {rough}." {
  Read rough
  Produce better: string "The better text."
  Continue
}
"""
DECIDE = """\
Decide classify "Judge the message." {
  Read text
  Answer_Questions {
    angry: true_or_false "Is the customer angry?"
  }
  Produce verdict
  Next_Step end
}
"""
UNLOOPED = ONE_STEP.replace("THEN", "Next_Step end")
LOOPED = ONE_STEP.replace("THEN", "Continue")
ANSWERING = LOOPED.replace("better: string", "better: true_or_false")

DECISION_CONFIG = '[decision_model]\nurl = "http://model/v1"\nmodel = "d3"\n'
ACCEPTED = '{"better": "Hi"}'
REFUSED = "not JSON"

NESTED_PASSES = [
    (api.LoopPosition(loop="outer", number=outer), api.LoopPosition(loop="inner", number=inner))
    for outer in (1, 2)
    for inner in (1, 2)
]


def _procedure(first: str, body: str) -> str:
    return (
        'Procedure polish "Improve a text."\n\n'
        'Start "Input." {\n  text: string "A text."\n  texts: list "Texts."\n'
        f"  Next_Step {first}\n}}\n\n{body}\n"
        'End "The output." {\n  Read text\n}\n'
    )


def _loop(header: str, body: str, then: str = "Next_Step end") -> str:
    return f"{header} {{\n{body}\n{then}\n}}\n"


def _nested(body: str) -> str:
    inner = _loop("Loop inner 2 Times", body, "Continue")
    return _procedure("outer", _loop("Loop outer 2 Times", inner))


def _rounds(body: str) -> str:
    return _procedure("rounds", _loop("Loop rounds 2 Times", body))


class Clock:
    """Time passes only when a port says that its work took some."""

    def __init__(self) -> None:
        self.elapsed = 0.0

    def now(self) -> datetime:
        return datetime(2026, 1, 2, tzinfo=UTC)

    def monotonic(self) -> float:
        return self.elapsed


class Agent:
    """Gives its answers in order, and the last one from then on."""

    def __init__(self, *answers: str) -> None:
        self.answers = answers
        self.steps: list[str] = []

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        self.steps.append(request.step)
        return api.AgentReply(text=self.answers[min(len(self.steps), len(self.answers)) - 1])


class NoScripts:
    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        raise AssertionError(script)

    def interpreter_version(self) -> tuple[int, ...]:
        raise AssertionError


class Store:
    """Keeps a copy of each record saved: the run goes on changing the one it gave."""

    def __init__(self) -> None:
        self.saved: list[api.JsonObject] = []

    def save(self, _run_id: str, record: api.JsonObject) -> None:
        self.saved.append(copy.deepcopy(record))

    def trace(self) -> list[api.JsonObject]:
        """The trace of the last run file."""
        entries = self.saved[-1]["trace"]
        assert isinstance(entries, list)
        return [entry for entry in entries if isinstance(entry, dict)]


class Observer:
    """Keeps each event with the status the run file had when the event was told."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.events: list[api.RunEvent] = []
        self.statuses: list[api.JsonValue] = []

    def notify(self, event: api.RunEvent) -> None:
        self.events.append(event)
        self.statuses.append(self.store.saved[-1]["status"] if self.store.saved else None)

    def status_at_the_end_of(self, step: str) -> tuple[str, api.JsonValue]:
        """How the observer was told the step ended, and what the run file said by then."""
        return next(
            (event.status, status)
            for event, status in zip(self.events, self.statuses, strict=True)
            if isinstance(event, api.StepFinished) and event.step == step
        )


@dataclass(frozen=True)
class StopAfter:
    """Asks the run to stop once the agent has been asked `questions` times."""

    agent: Agent
    questions: int

    def requested(self) -> bool:
        return len(self.agent.steps) >= self.questions


@dataclass(frozen=True)
class Decisions:
    """A decision model that takes `seconds` to answer."""

    clock: Clock
    seconds: float

    def post(self, _url: str, _body: api.JsonObject) -> api.HttpReply:
        self.clock.elapsed += self.seconds
        answers = {"angry": {"type": "noul", "noul": 0.9}}
        return api.HttpReply(status=200, text=json.dumps({"model": "d3", "answers": answers}))


@dataclass
class Bench:
    """Runs a procedure text with in-memory ports and keeps what they saw."""

    folder: Path
    store: Store = field(default_factory=Store)
    clock: Clock = field(default_factory=Clock)

    def __post_init__(self) -> None:
        self.observer = Observer(self.store)

    def load(self, procedure: str, config: str = "") -> api.LoadedProcedure:
        (self.folder / "procedure.aip").write_text(procedure, encoding="utf-8")
        if config:
            (self.folder / "aipr.toml").write_text(config, encoding="utf-8")
        return api.load(self.folder)

    def run(
        self, procedure: str, agent: Agent, stop_after: int | None = None, config: str = ""
    ) -> api.RunResult:
        ports = api.RunPorts(
            agent=agent,
            scripts=NoScripts(),
            store=self.store,
            clock=self.clock,
            decisions=Decisions(self.clock, 1.5),
            observer=self.observer,
            cancellation=None if stop_after is None else StopAfter(agent, stop_after),
        )
        inputs: api.JsonObject = {"text": "Hello", "texts": ["a", "b"]}
        loaded = self.load(procedure, config)
        return api.run(loaded, inputs, ports, api.RunOptions(run_id="case-1"))


@pytest.fixture
def bench(tmp_path: Path) -> Bench:
    return Bench(tmp_path)


def test_the_observer_hears_that_a_step_failed_once_the_failed_run_is_saved(bench: Bench) -> None:
    bench.run(_procedure("improve", UNLOOPED), Agent(REFUSED))

    assert bench.observer.status_at_the_end_of("improve") == ("failed", "failed")


def test_the_observer_hears_that_a_step_was_cancelled_once_the_cancelled_run_is_saved(
    bench: Bench,
) -> None:
    bench.run(_procedure("improve", UNLOOPED), Agent(REFUSED), stop_after=1)

    assert bench.observer.status_at_the_end_of("improve") == ("cancelled", "cancelled")


def test_the_end_of_a_step_in_nested_loops_names_every_pass_outermost_first(bench: Bench) -> None:
    bench.run(_nested(LOOPED), Agent(ACCEPTED))

    ended = [event for event in bench.observer.events if isinstance(event, api.StepFinished)]
    assert [event.passes for event in ended if event.step == "improve"] == NESTED_PASSES


def test_an_accepted_attempt_in_nested_loops_names_every_pass_outermost_first(
    bench: Bench,
) -> None:
    bench.run(_nested(LOOPED), Agent(ACCEPTED))

    accepted = [event for event in bench.observer.events if isinstance(event, api.AttemptAccepted)]
    assert [event.passes for event in accepted] == NESTED_PASSES


def test_a_rejected_attempt_in_nested_loops_names_every_pass_outermost_first(bench: Bench) -> None:
    bench.run(_nested(LOOPED), Agent(ACCEPTED, REFUSED, ACCEPTED))

    rejected = [event for event in bench.observer.events if isinstance(event, api.AttemptRejected)]
    assert [event.passes for event in rejected] == [NESTED_PASSES[1]]


@pytest.mark.parametrize(
    "procedure",
    [
        pytest.param(
            _procedure("each", _loop("For each Over texts As one, At_Most 5", TWO_STEPS)), id="for"
        ),
        pytest.param(_nested(TWO_STEPS), id="nested"),
    ],
)
def test_a_run_cancelled_in_the_middle_of_a_loop_runs_no_further_step(
    bench: Bench, procedure: str
) -> None:
    agent = Agent('{"rough": "Hey"}', ACCEPTED, '{"rough": "Hey"}', ACCEPTED)

    result = bench.run(procedure, agent, stop_after=3)

    assert (result.status, agent.steps) == ("cancelled", ["draft", "polish", "draft"])


def test_a_step_cancelled_between_attempts_in_a_loop_is_traced_with_its_pass(bench: Bench) -> None:
    bench.run(_rounds(LOOPED), Agent(ACCEPTED, REFUSED), stop_after=2)

    cut = bench.store.trace()[-1]
    assert (cut["status"], cut["pass"], cut["passes"]) == (
        "cancelled",
        2,
        [{"loop": "rounds", "pass": 2}],
    )


def test_each_step_is_traced_with_the_seconds_the_clock_of_the_run_measured(bench: Bench) -> None:
    bench.run(_procedure("classify", DECIDE), Agent(ACCEPTED), config=DECISION_CONFIG)

    seconds = [(entry["step"], entry["seconds"]) for entry in bench.store.trace()]
    assert seconds == [("start", 0.0), ("classify", 1.5), ("end", 0.0)]


def test_a_decision_is_traced_with_the_seconds_its_model_took(bench: Bench) -> None:
    bench.run(_procedure("classify", DECIDE), Agent(ACCEPTED), config=DECISION_CONFIG)

    assert bench.store.trace()[1]["model_seconds"] == 1.5


def test_an_agent_has_three_attempts_unless_the_options_say_otherwise(bench: Bench) -> None:
    agent = Agent(REFUSED)

    bench.run(_procedure("improve", UNLOOPED), agent)

    assert agent.steps == ["improve"] * 3


def test_the_time_of_each_step_is_recorded_unless_the_options_say_otherwise(bench: Bench) -> None:
    bench.run(_procedure("improve", UNLOOPED), Agent(ACCEPTED))

    assert {entry.get("at") for entry in bench.store.trace()} == {"2026-01-02T00:00:00.000+00:00"}


@pytest.mark.parametrize(
    ("header", "form", "at_most"),
    [
        ("Loop rounds Until better == true, At_Most 4", "until", 4),
        ("Loop rounds 6 Times", "times", 6),
        ("Loop rounds Over texts As one, At_Most 7", "over", 7),
        ("For rounds Over texts As one, At_Most 8", "for", 8),
    ],
)
def test_the_graph_gives_the_cap_of_a_loop_of_every_form(
    bench: Bench, header: str, form: str, at_most: int
) -> None:
    loaded = bench.load(_procedure("rounds", _loop(header, ANSWERING)))

    loops = api.graph(loaded)["loops"]
    assert isinstance(loops, list)
    assert [(loop["form"], loop["at_most"]) for loop in loops if isinstance(loop, dict)] == [
        (form, at_most)
    ]
