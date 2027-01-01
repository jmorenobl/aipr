"""A run that stops at a step for an answer from outside, with in-memory fakes of the ports."""

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from aipr import api
from aipr.cli.exits import EXIT_PAUSED
from aipr.cli.report import report_run
from aipr.errors import ProcedureError, UsageError
from aipr.execution.pausing import pause_object, pause_task
from aipr.execution.runner import RunIdentity, run_procedure
from aipr.language.parser import parse_config
from aipr.model import Config, Field, Loop, LoopPass, Procedure, Step
from tests.unit.registries import (
    VERSION,
    FakeStore,
    NoScripts,
    StoppedClock,
    registry_for,
)

START = Step("start", "start", produces=(Field("text", "string"),), next_step="review")
REVIEW = Step(
    "review",
    "agent",
    instruction="Review: {text}",
    reads=("text",),
    produces=(
        Field("verdict", "choice", "The verdict.", ("yes", "no")),
        Field("reason", "string", "Why."),
    ),
    references=(("references/policy.md", "The policy."),),
    next_step="end",
)
END = Step("end", "end", reads=("verdict",))
PROCEDURE = Procedure("review", (START, REVIEW, END))
POLL = Step("poll", "agent", instruction="Again?", produces=(Field("done", "true_or_false"),))


class NeverAsked:
    """An agent that fails the test if it is asked anything."""

    def ask(self, prompt: str) -> str:
        raise AssertionError(f"nobody should be asked: {prompt}")


def _pause() -> tuple[api.RunResult, FakeStore]:
    store = FakeStore()
    registry = registry_for(NeverAsked(), NoScripts(), Config(()), 3)
    identity = RunIdentity("r1", VERSION, pausing=frozenset({"review"}))
    return run_procedure(PROCEDURE, {"text": "hi"}, registry, store, identity), store


def test_a_run_pauses_at_a_step_that_pauses_and_asks_nobody() -> None:
    result, _store = _pause()
    assert result.status == "paused"


def test_a_paused_run_file_is_not_done() -> None:
    _result, store = _pause()
    saved = store.saved[-1]
    assert (saved["status"], saved["done"]) == ("paused", False)


def test_a_paused_run_file_says_where_to_go_on() -> None:
    _result, store = _pause()
    assert store.saved[-1]["position"] == {"step": "review", "exited": [], "loops": []}


def test_the_result_of_a_paused_run_has_the_pause_of_its_run_file() -> None:
    result, store = _pause()
    assert result.pause == store.saved[-1]["pause"]


def test_the_first_pause_is_number_one_and_says_its_step() -> None:
    result, _store = _pause()
    assert result.pause is not None
    assert (result.pause["id"], result.pause["kind"], result.pause["step"]) == (1, "task", "review")


def test_the_task_of_a_pause_says_what_is_needed_to_answer_it() -> None:
    result, _store = _pause()
    assert result.pause is not None
    assert result.pause["tasks"] == [
        {
            "index": 0,
            "pass": None,
            "passes": [],
            "prompt": "Review: hi",
            "state": {"text": "hi"},
            "references": [{"path": "references/policy.md", "description": "The policy."}],
            "answer_with": {"verdict": "choice", "reason": "string"},
            "labels": {"verdict": ["yes", "no"]},
            "descriptions": {"verdict": "The verdict.", "reason": "Why."},
        }
    ]


def _looped(form: str) -> tuple[Procedure, tuple[LoopPass, ...]]:
    loop = Loop("rounds", "done", 2, False, ("poll",), "end", 0, 0, form=form)
    return Procedure("p", (START, POLL, END), (loop,)), (LoopPass("rounds", 2, 2, "Loop"),)


def test_a_task_in_a_loop_with_a_cap_counts_its_pass_from_zero_and_says_if_it_is_last() -> None:
    procedure, passes = _looped("until")
    task = pause_task(procedure, POLL, POLL, {}, passes)
    assert (task["pass"], task["passes"]) == (1, [{"loop": "rounds", "pass": 1}])
    assert (task["pass_of"], task["last_pass"]) == (2, True)


def test_a_task_in_a_loop_over_a_list_has_no_cap() -> None:
    procedure, passes = _looped("over")
    task = pause_task(procedure, POLL, POLL, {}, passes)
    assert "pass_of" not in task
    assert "last_pass" not in task


def test_a_pause_object_has_the_keys_the_run_file_keeps() -> None:
    assert pause_object(2, "review", "now", []) == {
        "id": 2,
        "kind": "task",
        "step": "review",
        "since": "now",
        "tasks": [],
    }


def test_pause_in_aipr_toml_is_read() -> None:
    config = parse_config("[steps.review]\npause = true\n")
    assert config.for_step("review").pause is True


def test_a_step_does_not_pause_unless_aipr_toml_says_so() -> None:
    assert parse_config("[steps.review]\nchecks = []\n").for_step("review").pause is False


def test_a_pause_that_is_not_true_or_false_is_not_valid() -> None:
    with pytest.raises(ProcedureError, match="pause must be true or false"):
        parse_config('[steps.review]\npause = "yes"\n')


def test_a_key_that_a_step_of_aipr_toml_does_not_have_is_not_valid() -> None:
    with pytest.raises(ProcedureError, match="review has an unknown key: pauses"):
        parse_config("[steps.review]\npauses = true\n")


def test_the_cli_reports_a_paused_run_with_its_pause_and_exit_code_4(
    capsys: pytest.CaptureFixture[str],
) -> None:
    result, _store = _pause()
    assert report_run(result) == EXIT_PAUSED
    printed = json.loads(capsys.readouterr().out)
    assert (printed["done"], printed["pause"]) == (False, result.pause)


NOTE = """\
Procedure note "Write a note."

Start "Input." {
  text: string "A text."
  Next_Step write
}

Task_Agent write "Write: {text}" {
  Read text
  Produce note: string "The note."
  Next_Step end
}

End "The output." {
  Read note
}
"""


class SavesOnly:
    def save(self, _run_id: str, _record: api.JsonObject) -> None:
        raise AssertionError("nothing should be saved")


class Asleep:
    """A script port that is never used."""

    def run(
        self, _script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        raise AssertionError("no script expected")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


def _ports(store: api.RunStore) -> api.RunPorts:
    return api.RunPorts(agent=None, scripts=Asleep(), store=store, clock=StoppedClock())


def test_a_store_that_cannot_save_only_if_paused_is_refused_before_anything_is_saved(
    tmp_path: Path,
) -> None:
    (tmp_path / "procedure.aip").write_text(NOTE, encoding="utf-8")
    loaded = api.load(tmp_path)
    with pytest.raises(
        UsageError, match="step write can pause and the store has no save_if_paused"
    ):
        api.run(loaded, {"text": "hi"}, _ports(SavesOnly()), api.RunOptions(run_id="r1"))
