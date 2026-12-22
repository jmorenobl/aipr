"""Unit tests of aipr.authoring.make with in-memory fakes."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from aipr.adapters.workspace import validate_in_temp_dir, write_files
from aipr.authoring.make import build_prompt, make_procedure, path_problem
from aipr.errors import AgentUnavailableError, MakeFailedError


@dataclass
class FakeAgent:
    answers: list[str]
    prompts: list[str] = field(default_factory=list)

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answers[min(len(self.prompts), len(self.answers)) - 1]


def _answer(files: Mapping[str, str]) -> str:
    return json.dumps({"files": files})


def _accept(files: Mapping[str, str]) -> str | None:
    return None


def _reject(files: Mapping[str, str]) -> str | None:
    return "missing_end"


def test_first_valid_answer_is_returned() -> None:
    agent = FakeAgent([_answer({"procedure.aip": "x"})])
    result = make_procedure("d", [], agent, _accept, 3)
    assert result.files == {"procedure.aip": "x"}
    assert result.log == ("attempt 1: ok",)


def test_rejection_goes_back_in_the_next_prompt() -> None:
    agent = FakeAgent([_answer({"procedure.aip": "x"})])
    with pytest.raises(MakeFailedError, match="attempt 2: 1 error: missing_end"):
        make_procedure("d", [], agent, _reject, 2)
    assert "rejected: missing_end" in agent.prompts[1]


def test_answer_without_files_is_rejected() -> None:
    with pytest.raises(MakeFailedError, match="not a JSON object"):
        make_procedure("d", [], FakeAgent(["nope"]), _accept, 1)


def test_an_agent_that_does_not_run_fails_make_with_the_attempts_made() -> None:
    class Unavailable:
        def ask(self, _prompt: str) -> str:
            raise AgentUnavailableError("no such file")

    with pytest.raises(MakeFailedError) as failure:
        make_procedure("d", [], Unavailable(), _accept, 3)
    assert str(failure.value) == "attempt 1: the agent command did not run: no such file"


def test_path_outside_the_allowed_ones_is_rejected() -> None:
    agent = FakeAgent([_answer({"evil.txt": "x"})])
    with pytest.raises(MakeFailedError, match="not allowed"):
        make_procedure("d", [], agent, _accept, 1)


def test_every_path_that_is_not_allowed_counts_as_one_error() -> None:
    agent = FakeAgent([_answer({"../a": "x", "/b": "x", "c; d.txt": "x"})])
    with pytest.raises(MakeFailedError, match="attempt 1: 3 errors: "):
        make_procedure("d", [], agent, _accept, 1)


def test_diagnostic_lines_count_one_error_each() -> None:
    def two_lines(files: Mapping[str, str]) -> str | None:
        return "one\ntwo"

    agent = FakeAgent([_answer({"procedure.aip": "x"})])
    with pytest.raises(MakeFailedError, match="attempt 1: 2 errors: one\ntwo"):
        make_procedure("d", [], agent, two_lines, 1)


@pytest.mark.parametrize(
    "path",
    [
        "/etc/x",
        "../x",
        "scripts/../../x",
        "assets/..\\..\\x",
        "C:\\x",
        "C:x",
        "\\\\server\\share\\x",
    ],
)
def test_unsafe_paths_are_rejected(path: str) -> None:
    assert path_problem(path) is not None


@pytest.mark.parametrize("path", ["procedure.aip", "aipr.toml", "scripts/a.py", "assets/b.txt"])
def test_allowed_paths_are_accepted(path: str) -> None:
    assert path_problem(path) is None


def test_prompt_carries_description_and_context() -> None:
    prompt = build_prompt("Greet", ["ctx"], None)
    assert "Step: make" in prompt
    assert "Greet" in prompt
    assert "ctx" in prompt


def test_write_files_creates_nested_folders(tmp_path: Path) -> None:
    write_files(tmp_path / "out", {"scripts/a.py": "print()"})
    assert (tmp_path / "out" / "scripts" / "a.py").read_text(encoding="utf-8") == "print()"


def test_invalid_folder_reports_diagnostics() -> None:
    assert validate_in_temp_dir({"procedure.aip": "garbage"}) is not None


def test_files_that_cannot_be_written_are_a_rejection_not_a_crash() -> None:
    files = {"assets/a": "x", "assets/a/b": "y"}
    assert (validate_in_temp_dir(files) or "").startswith("the files cannot be written: ")
