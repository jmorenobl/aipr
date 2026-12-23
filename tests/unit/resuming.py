"""What the tests of resuming a run share: a procedure with nested loops and in-memory ports."""

import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from aipr import api
from tests.unit.registries import NoScripts, StoppedClock, Store

NESTED = """\
Procedure nest "Loops inside loops."

Start "Input." {
  items: list "The items."
  Next_Step prep
}

Task_Agent prep "Prepare {items}." {
  Read items
  Produce plan: string "The plan."
  Next_Step warm
}

Loop warm 2 Times {
  Task_Agent stretch "Stretch {plan}." {
    Read plan
    Produce plan: string "The plan."
    Continue
  }

  Next_Step each
}

For each Over items As item, At_Most 3, Collect note Into notes {
  Task_Agent open "Open {item} with {plan}." {
    Read item, plan
    Produce draft: string "The draft."
    Next_Step polish
  }

  Loop polish 2 Times {
    Task_Agent improve "Improve {item}: {draft}." {
      Read item, draft
      Produce draft: string "The draft."
      Continue
    }

    Next_Step close
  }

  Task_Agent close "Close {item}: {draft}." {
    Read item, draft
    Produce note: string "The note."
    Continue
  }

  Next_Step settle
}

Loop settle Until done, At_Most 3 {
  Task_Agent tidy "Tidy {notes}." {
    Read notes
    Produce done: true_or_false "Whether it is done."
    Continue
  }

  Next_Step end
}

End "The notes." {
  Read notes, plan, settle.iterations
}
"""
INPUTS: api.JsonObject = {"items": ["a", "b"]}
CALLS = 13
"""The questions a run of NESTED asks: 1 + 2 + 2 * 4 + 2."""
KEYS = {
    "prep": "plan",
    "stretch": "plan",
    "open": "draft",
    "improve": "draft",
    "close": "note",
    "tidy": "done",
}


def answer(step: str, prompt: str) -> str:
    """What every run of NESTED answers: a function of the prompt, so the same question is
    answered the same way whenever it is asked."""
    if step == "tidy":
        return json.dumps({"done": "pass 2 of" in prompt})
    return json.dumps({KEYS[step]: hashlib.sha1(prompt.encode()).hexdigest()[:8]})


class Agent:
    """Answers by `answer`, except the question number `fail_at` (from 0), which it fumbles."""

    def __init__(self, fail_at: int | None = None) -> None:
        self.fail_at = fail_at
        self.asked: list[tuple[str, str]] = []

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        number = len(self.asked)
        self.asked.append((request.step, request.prompt))
        if number == self.fail_at:
            return api.AgentReply(text="{}")
        return api.AgentReply(text=answer(request.step, request.prompt))


class CancelFrom:
    """Asks the run to stop once `asks` questions were asked of it, from the first if 0."""

    def __init__(self, agent: Agent, asks: int) -> None:
        self.agent = agent
        self.asks = asks

    def requested(self) -> bool:
        return len(self.agent.asked) >= self.asks


def write_folder(root: Path, source: str = NESTED) -> Path:
    folder = root / "nest"
    folder.mkdir()
    (folder / "procedure.aip").write_text(source, encoding="utf-8")
    return folder


def ports_for(agent: Agent, store: Store, cancellation: CancelFrom | None = None) -> api.RunPorts:
    return api.RunPorts(
        agent=agent,
        scripts=NoScripts(),
        store=store,
        clock=StoppedClock(),
        cancellation=cancellation,
    )


def options(run_id: str = "case-1") -> api.RunOptions:
    return api.RunOptions(run_id=run_id, max_attempts=1, record_times=False)


@dataclass(frozen=True)
class Ended:
    """How a run or a resume of NESTED ended: a copy of the run file it left, and what it asked."""

    result: api.RunResult
    run_file: api.JsonObject
    asked: list[tuple[str, str]]


def run_nested(
    loaded: api.LoadedProcedure, *, fail_at: int | None = None, cancel_at: int | None = None
) -> Ended:
    """Run it whole, or up to the question that fails or the one it is cancelled at."""
    agent, store = Agent(fail_at), Store()
    ports = ports_for(agent, store, None if cancel_at is None else CancelFrom(agent, cancel_at))
    result = api.run(loaded, INPUTS, ports, options())
    return Ended(result, deepcopy(store.runs["case-1"]), agent.asked)


def resume_nested(
    loaded: api.LoadedProcedure,
    run_file: api.JsonObject,
    *,
    fail_at: int | None = None,
    cancel_at: int | None = None,
) -> Ended:
    agent, store = Agent(fail_at), Store()
    ports = ports_for(agent, store, None if cancel_at is None else CancelFrom(agent, cancel_at))
    result = api.resume(loaded, run_file, ports, options())
    return Ended(result, deepcopy(store.runs["case-1"]), agent.asked)


def as_list(value: api.JsonValue) -> list[api.JsonValue]:
    assert isinstance(value, list)
    return value
