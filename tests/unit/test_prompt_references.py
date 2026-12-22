from collections.abc import Sequence
from dataclasses import dataclass

import pytest

from aipr.adapters.processes import PromptAgent
from aipr.executors import AgentExecutor, build_prompt
from aipr.model import Config, JsonObject, Step
from aipr.ports import ScriptResult

HEADING = "References, files to read only if the task calls for them:"


def _step(*references: tuple[str, str]) -> Step:
    return Step("s", "agent", references=references)


@pytest.mark.parametrize(
    ("reference", "line"),
    [
        (("references/a.md", "About {name}."), "- references/a.md: About {name}."),
        (("references/a.md", ""), "- references/a.md"),
    ],
)
def test_each_reference_is_listed_between_the_state_and_the_keys(
    reference: tuple[str, str], line: str
) -> None:
    lines = build_prompt(_step(reference), {}, None).splitlines()

    assert lines[3:] == [HEADING, line, "Answer with one JSON object with these keys:"]


def test_references_are_listed_in_order_at_their_located_paths() -> None:
    step = _step(("references/b.md", ""), ("references/a.md", ""))

    lines = build_prompt(step, {}, None, locate=lambda path: f"greet/{path}").splitlines()

    assert lines[4:6] == ["- greet/references/b.md", "- greet/references/a.md"]


def test_a_step_without_references_has_no_heading() -> None:
    assert HEADING not in build_prompt(_step(), {}, None)


@dataclass
class RecordingAgent:
    prompts: list[str]

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "not JSON" if len(self.prompts) == 1 else "{}"


class NoScripts:
    def run(
        self, script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        raise AssertionError(script)

    def interpreter_version(self) -> tuple[int, ...]:
        raise AssertionError


def test_every_attempt_lists_the_located_references() -> None:
    agent = RecordingAgent([])
    executor = AgentExecutor(
        PromptAgent(agent),
        NoScripts(),
        Config(()),
        2,
        locate=lambda path: f"greet/{path}",
    )

    executor(_step(("references/a.md", "")), {})

    assert ["- greet/references/a.md" in prompt for prompt in agent.prompts] == [True, True]
