"""A run with pauses ends as the same run in which the agent gives those answers.

Two nested For, a Loop Until and a Route, with any steps pausing, and failures, cancellations and
cuts in between. Every stop is read again from the JSON of the run file, as another process would.
"""

import json
import random
from collections.abc import Collection, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from aipr import api
from aipr.adapters import SystemClock
from tests.unit.registries import NoScripts

PROCEDURE = """\
Procedure two "Two Fors, a Loop and a route."

Start "Input." {
  teams: list "Teams."
  Next_Step each_team
}

For each_team Over teams As team, At_Most 4, Collect verdicts Into all {
  Task_Agent intro "Intro {team}." {
    Read team
    Produce people: list "People."
    Produce kind: choice [a, b] "Kind."
    Next_Step by_kind
  }
  Route by_kind {
    Read kind
    a -> each_person
    b -> other
  }
  Task_Agent other "Other {team}." {
    Read team
    Produce extra: string "Extra."
    Next_Step each_person
  }
  For each_person Over people As person, At_Most 4, Collect note Into verdicts {
    Task_Agent ask "Ask {person} of {team}." {
      Read person, team
      Produce draft: string "Draft."
      Next_Step polish
    }
    Loop polish Until good, At_Most 3, Else_Exit {
      Task_Agent review "Review {draft}." {
        Read draft
        Produce good: true_or_false "Good?"
        Next_Step fix
      }
      Task_Agent fix "Fix {draft}." {
        Read draft
        Produce draft: string "Draft."
        Continue
      }
      Next_Step sign
    }
    Task_Agent sign "Sign {draft} for {person}." {
      Read draft, person
      Produce note: string "Note."
      Continue
    }
    Continue
  }
  Next_Step last
}

Task_Agent last "Close {all}." {
  Read all
  Produce bye: string "Bye."
  Next_Step end
}

End "Out." {
  Read all, bye
}
"""
AGENT_STEPS = ("intro", "other", "ask", "review", "fix", "sign", "last")


def _answer(step: str, prompt: str, passes: Sequence[int]) -> api.JsonObject:
    """The answer to a question, the same whoever gives it."""
    seed = sum(map(ord, step + prompt)) + 7 * sum(passes)
    answers: dict[str, api.JsonObject] = {
        "intro": {"people": [f"p{each}" for each in range(seed % 4)], "kind": "ab"[seed % 2]},
        "other": {"extra": f"e{seed % 101}"},
        "ask": {"draft": f"d{seed % 97}"},
        "review": {"good": seed % 3 == 0},
        "fix": {"draft": f"f{seed % 89}"},
        "sign": {"note": f"n{seed % 83}"},
        "last": {"bye": f"b{seed % 79}"},
    }
    return answers[step]


@dataclass
class Agent:
    fails_at: Collection[int]
    calls: int = 0

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        self.calls += 1
        if self.calls in self.fails_at:
            raise api.AgentUnavailableError("down")
        prompt = request.prompt.split("\nState:")[0].split("\n")[-1]
        passes = [each.number for each in request.passes]
        return api.AgentReply(text=json.dumps(_answer(request.step, prompt, passes)))


@dataclass
class CancelsAt:
    questions: Collection[int]
    asked: int = 0

    def requested(self) -> bool:
        self.asked += 1
        return self.asked in self.questions


class Cut(BaseException):
    """The process died just after a save."""


@dataclass
class JsonStore:
    """Keeps the run file as text, so nothing is shared with the run that saved it."""

    cuts_at: Collection[int] = ()
    texts: dict[str, str] = field(default_factory=dict)
    saves: int = 0

    def save(self, run_id: str, record: api.JsonObject) -> None:
        self.texts[run_id] = json.dumps(record)
        self.saves += 1
        if self.saves in self.cuts_at:
            raise Cut

    def save_if_paused(self, run_id: str, record: api.JsonObject, pause_id: int) -> bool:
        if self.read()["status"] != "paused" or self.read()["pause"]["id"] != pause_id:
            return False
        self.save(run_id, record)
        return True

    def read(self) -> dict:
        return json.loads(self.texts["r"])


@dataclass
class Driven:
    run_file: dict = field(default_factory=dict)
    asked: list[tuple[str, str]] = field(default_factory=list)
    """Each task answered from outside: its step and its passes."""
    largest_pause: int = 0
    saves: int = 0


def _loaded(folder: Path, pausing: Collection[str]) -> api.LoadedProcedure:
    folder.mkdir(exist_ok=True)
    (folder / "procedure.aip").write_text(PROCEDURE, encoding="utf-8")
    config = "".join(f"[steps.{step}]\npause = true\n" for step in pausing)
    (folder / "aipr.toml").write_text(config, encoding="utf-8")
    return api.load(folder)


def _answers(pause: dict) -> api.PauseAnswers:
    given = {
        str(task["index"]): _answer(
            pause["step"], task["prompt"], [each["pass"] + 1 for each in task["passes"]]
        )
        for task in pause["tasks"]
    }
    return api.PauseAnswers(pause["id"], given)


def drive(
    loaded: api.LoadedProcedure,
    inputs: api.JsonObject,
    fails_at: Collection[int] = (),
    cancels_at: Collection[int] = (),
    cuts_at: Collection[int] = (),
) -> Driven:
    store = JsonStore(cuts_at)
    ports = api.RunPorts(
        agent=Agent(fails_at),
        scripts=NoScripts(),
        store=store,
        clock=SystemClock(),
        cancellation=CancelsAt(cancels_at),
    )
    options = api.RunOptions(run_id="r", record_times=False)
    driven = Driven()
    with suppress(Cut):
        api.run(loaded, inputs, ports, options)
    while store.read()["status"] != "done":
        driven.run_file = store.read()
        answers = None
        if driven.run_file["status"] == "paused":
            pause = driven.run_file["pause"]
            answers = _answers(pause)
            driven.asked += [(pause["step"], json.dumps(task["passes"])) for task in pause["tasks"]]
            driven.largest_pause = max(driven.largest_pause, len(pause["tasks"]))
        with suppress(Cut):
            api.resume(loaded, driven.run_file, ports, options, answers, interrupted=True)
    driven.run_file, driven.saves = store.read(), store.saves
    return driven


def _ran(run_file: dict) -> list[dict]:
    """What each step that ended read and gave, in the order of the trace."""
    kept = ("step", "passes", "input", "result", "iterations", "reason")
    return [
        {key: entry.get(key) for key in kept}
        for entry in run_file["trace"]
        if entry["status"] == "ok"
    ]


@pytest.mark.parametrize("seed", range(60))
def test_a_run_with_pauses_ends_as_one_whose_agent_gives_those_answers(
    tmp_path: Path, seed: int
) -> None:
    chance = random.Random(seed)
    teams: list[api.JsonValue] = [
        chance.choice("abcdefgh") * chance.randint(1, 4) for _ in range(chance.randint(0, 4))
    ]
    inputs: api.JsonObject = {"teams": teams}
    pausing = [step for step in AGENT_STEPS if chance.random() < 0.5]

    alone = drive(_loaded(tmp_path / "two", ()), inputs)
    paused = drive(
        _loaded(tmp_path / "two", pausing),
        inputs,
        fails_at={chance.randint(1, 40) for _ in range(3)},
        cancels_at={chance.randint(1, 80) for _ in range(3)},
        cuts_at={chance.randint(1, 60) for _ in range(4)},
    )

    assert paused.run_file["result"] == alone.run_file["result"]
    assert paused.run_file["state"] == alone.run_file["state"]
    assert _ran(paused.run_file) == _ran(alone.run_file)
    assert len(paused.asked) == len(set(paused.asked))


def test_the_passes_of_nested_fors_that_wait_at_one_step_are_asked_together(
    tmp_path: Path,
) -> None:
    paused = drive(_loaded(tmp_path / "two", AGENT_STEPS), {"teams": ["red", "blue", "x", "y"]})

    assert paused.largest_pause > 4


def test_a_run_cut_after_any_save_goes_on_to_the_same_end(tmp_path: Path) -> None:
    loaded = _loaded(tmp_path / "two", ("other", "sign"))
    inputs: api.JsonObject = {"teams": ["red", "blue", "x"]}
    whole = drive(loaded, inputs)

    for save in range(1, whole.saves + 1):
        cut = drive(loaded, inputs, cuts_at={save})

        assert cut.run_file["result"] == whole.run_file["result"], save
        assert cut.run_file["state"] == whole.run_file["state"], save
        assert _ran(cut.run_file) == _ran(whole.run_file), save
        assert cut.asked == whole.asked, save
        assert cut.saves == whole.saves, save
