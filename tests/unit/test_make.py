"""Unit tests of aipr.authoring.make with in-memory fakes of its ports."""

import json
import re
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import pytest

from aipr.authoring.answer import path_problem
from aipr.authoring.folder import FolderReader, read_in_temp_dir, write_files
from aipr.authoring.make import MakeContext, MakeOptions, MakePorts, Outcome, make_folder
from aipr.authoring.prompt import build_prompt
from aipr.errors import AgentUnavailableError, AiprError, ProcedureError, UsageError
from aipr.language.parser import parse_config
from aipr.model import JsonObject
from aipr.ports import AgentPort, AgentReply, AgentRequest, MakeAttempt, MakeCandidate, Usage

GRAPH: JsonObject = {"nodes": []}


@dataclass
class FakeAgent:
    answers: list[str]
    requests: list[AgentRequest] = field(default_factory=list)

    def ask(self, request: AgentRequest) -> AgentReply:
        self.requests.append(request)
        index = min(len(self.requests), len(self.answers)) - 1
        return AgentReply(text=self.answers[index], usage=Usage(input_tokens=index + 1))

    @property
    def prompts(self) -> list[str]:
        return [request.prompt for request in self.requests]


class Unavailable:
    def ask(self, _request: AgentRequest) -> AgentReply:
        raise AgentUnavailableError("no such file")


@dataclass
class FakeCheck:
    to_give: list[str]
    seen: list[MakeCandidate] = field(default_factory=list)

    def problems(self, candidate: MakeCandidate) -> Sequence[str]:
        self.seen.append(candidate)
        return self.to_give


@dataclass
class Told:
    attempts: list[MakeAttempt] = field(default_factory=list)

    def notify(self, attempt: MakeAttempt) -> None:
        self.attempts.append(attempt)


@dataclass
class StopAfter:
    """Asks for the stop once it has been asked `after` times without."""

    after: int
    asked: int = 0

    def requested(self) -> bool:
        self.asked += 1
        return self.asked > self.after


def _answer(files: Mapping[str, str]) -> str:
    return json.dumps({"files": files})


def _accepts(folder: Path) -> JsonObject:
    return GRAPH


def _refuses(text: str) -> FolderReader:
    def read(folder: Path) -> JsonObject:
        raise AiprError(text)

    return read


def _make(
    agent: AgentPort,
    read: FolderReader = _accepts,
    options: MakeOptions | None = None,
    ports: MakePorts | None = None,
) -> Outcome:
    return make_folder("d", ports or MakePorts(agent=agent), options or MakeOptions(), read)


def _one_file() -> FakeAgent:
    return FakeAgent([_answer({"procedure.aip": "x"})])


def test_first_valid_answer_is_made_with_its_files() -> None:
    result = _make(_one_file(), options=MakeOptions(max_attempts=3)).result
    assert (result.status, dict(result.files), len(result.attempts)) == (
        "made",
        {"procedure.aip": "x"},
        1,
    )


def test_an_accepted_attempt_has_no_problems_and_its_usage() -> None:
    attempt = _make(_one_file()).result.attempts[0]
    assert (attempt.problems, attempt.usage, attempt.answered) == ((), Usage(input_tokens=1), True)


def test_an_accepted_attempt_has_no_rejection() -> None:
    assert _make(_one_file()).rejections == (None,)


def test_the_requests_are_for_step_make_with_the_make_id_and_the_attempt() -> None:
    agent = _one_file()
    _make(agent, _refuses("missing_end"), MakeOptions(make_id="case-1", max_attempts=2))
    assert [(r.step, r.role, r.run_id, r.attempt) for r in agent.requests] == [
        ("make", "agent", "case-1", 1),
        ("make", "agent", "case-1", 2),
    ]


def test_rejection_goes_back_in_the_next_prompt() -> None:
    agent = _one_file()
    result = _make(agent, _refuses("missing_end"), MakeOptions(max_attempts=2)).result
    assert (result.status, dict(result.files)) == ("failed", {})
    assert "rejected: missing_end" in agent.prompts[1]
    assert "rejected" not in agent.prompts[0]


def test_a_rejected_attempt_keeps_its_usage_and_its_text() -> None:
    outcome = _make(_one_file(), _refuses("missing_end"), MakeOptions(max_attempts=1))
    rejection = outcome.rejections[0]
    assert outcome.result.attempts[0].usage == Usage(input_tokens=1)
    assert rejection is not None
    assert (rejection.count, rejection.text) == (1, "missing_end")


def test_answer_without_files_is_rejected() -> None:
    outcome = _make(FakeAgent(["nope"]), options=MakeOptions(max_attempts=1))
    assert outcome.result.status == "failed"
    assert "not a JSON object" in outcome.result.attempts[0].problems[0]


def test_an_agent_that_does_not_run_fails_the_make_with_its_cause() -> None:
    outcome = _make(Unavailable(), options=MakeOptions(max_attempts=3))
    attempt = outcome.result.attempts[0]
    assert outcome.result.status == "failed"
    assert len(outcome.result.attempts) == 1
    assert (attempt.answered, attempt.usage) == (False, None)
    assert attempt.problems == ("the agent command did not run: no such file",)


def test_path_outside_the_allowed_ones_is_rejected() -> None:
    outcome = _make(FakeAgent([_answer({"evil.txt": "x"})]), options=MakeOptions(max_attempts=1))
    assert outcome.result.attempts[0].problems == ("evil.txt: path is not allowed",)


def test_every_path_that_is_not_allowed_counts_as_one_problem_joined_with_semicolons() -> None:
    agent = FakeAgent([_answer({"../a": "x", "/b": "x", "c; d.txt": "x"})])
    outcome = _make(agent, options=MakeOptions(max_attempts=1))
    rejection = outcome.rejections[0]
    assert rejection is not None
    assert rejection.count == 3
    problems = outcome.result.attempts[0].problems
    assert len(problems) == 3
    assert rejection.text == "; ".join(problems)


def test_diagnostic_lines_are_one_problem_each_and_go_back_as_they_are() -> None:
    outcome = _make(_one_file(), _refuses("one\ntwo"), MakeOptions(max_attempts=1))
    rejection = outcome.rejections[0]
    assert outcome.result.attempts[0].problems == ("one", "two")
    assert rejection is not None
    assert (rejection.count, rejection.text) == (2, "one\ntwo")


def test_the_check_is_shown_the_whole_folder_and_its_graph() -> None:
    check = FakeCheck([])
    _make(_one_file(), ports=MakePorts(agent=_one_file(), check=check))
    assert [(dict(c.files), c.graph) for c in check.seen] == [({"procedure.aip": "x"}, GRAPH)]


def test_each_problem_of_the_check_is_one_problem_and_costs_an_attempt() -> None:
    check = FakeCheck(["first", "second"])
    ports = MakePorts(agent=_one_file(), check=check)
    outcome = _make(_one_file(), options=MakeOptions(max_attempts=2), ports=ports)
    assert outcome.result.status == "failed"
    assert [attempt.problems for attempt in outcome.result.attempts] == [("first", "second")] * 2


def test_the_check_is_not_asked_about_a_folder_that_is_not_valid() -> None:
    check = FakeCheck(["never"])
    ports = MakePorts(agent=_one_file(), check=check)
    _make(_one_file(), _refuses("bad"), MakeOptions(max_attempts=1), ports)
    assert check.seen == []


def test_the_observer_is_told_each_attempt_in_order() -> None:
    told = Told()
    ports = MakePorts(agent=_one_file(), observer=told)
    result = _make(_one_file(), _refuses("bad"), MakeOptions(max_attempts=2), ports).result
    assert tuple(told.attempts) == result.attempts


def test_a_make_cancelled_before_an_attempt_asks_the_agent_no_more() -> None:
    agent = _one_file()
    ports = MakePorts(agent=agent, cancellation=StopAfter(1))
    result = _make(agent, _refuses("bad"), MakeOptions(max_attempts=3), ports).result
    assert (result.status, len(result.attempts), len(agent.requests)) == ("cancelled", 1, 1)


def test_given_files_are_in_the_folder_checked_and_in_the_result() -> None:
    check = FakeCheck([])
    agent = _one_file()
    options = MakeOptions(given={"scripts/a.py": "print()"})
    result = _make(agent, options=options, ports=MakePorts(agent=agent, check=check)).result
    assert sorted(result.files) == ["procedure.aip", "scripts/a.py"]
    assert sorted(check.seen[0].files) == ["procedure.aip", "scripts/a.py"]


@pytest.mark.parametrize("path", ["scripts/a.py", "scripts/./a.py", "scripts//a.py"])
def test_an_answer_that_writes_a_given_file_is_rejected_under_any_spelling(path: str) -> None:
    agent = FakeAgent([_answer({"procedure.aip": "x", path: "y"})])
    options = MakeOptions(given={"scripts/a.py": "print()"}, max_attempts=1)
    attempt = _make(agent, options=options).result.attempts[0]
    assert attempt.problems == (f"{path}: this file is given",)


def test_an_answer_that_writes_outside_the_writable_directories_is_rejected() -> None:
    agent = FakeAgent([_answer({"procedure.aip": "x", "assets/a.md": "y"})])
    options = MakeOptions(writable=frozenset({"scripts"}), max_attempts=1)
    attempt = _make(agent, options=options).result.attempts[0]
    assert attempt.problems == ("assets/a.md: path is not allowed",)


def test_the_prompt_names_the_given_files_and_where_to_write() -> None:
    agent = _one_file()
    options = MakeOptions(
        given={"scripts/a.py": "print()", "aipr.toml": ""}, writable=frozenset({"scripts"})
    )
    _make(agent, options=options)
    assert "leave them out of your answer: scripts/a.py, aipr.toml" in agent.prompts[0]
    assert (
        "Write only here, whatever is said above: procedure.aip, aipr.toml, scripts/"
        in agent.prompts[0]
    )


def test_the_prompt_has_the_context_as_the_command_line_writes_it() -> None:
    agent = _one_file()
    options = MakeOptions(context=(MakeContext(name="policy.md", text="No refunds."),))
    _make(agent, options=options)
    assert agent.prompts[0].endswith("Context policy.md:\nNo refunds.")


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (MakeOptions(given={"../x": "y"}), "../x: path must be relative and stay inside"),
        (MakeOptions(given={"notes.md": "y"}), "notes.md: path is not allowed"),
        (MakeOptions(given={"procedure.aip": "y"}), "procedure.aip: the agent writes it"),
        (MakeOptions(writable=frozenset({"secrets"})), "writable may only name"),
    ],
)
def test_options_that_no_folder_can_have_are_refused_before_the_agent_is_asked(
    options: MakeOptions, message: str
) -> None:
    agent = _one_file()
    with pytest.raises(UsageError, match=message):
        _make(agent, options=options)
    assert agent.requests == []


@pytest.mark.parametrize(
    ("given", "reason"),
    [
        ({"assets/a": "x", "assets/a/b": "y"}, "assets/a/b: File exists"),
        ({"assets/a/b": "y", "assets/a": "x"}, "assets/a: Is a directory"),
        ({"assets/ok": "x", "assets/a\x00b": "x"}, "assets/a\x00b: embedded null byte"),
        ({"assets/ok": "x", "assets/a": "\ud800"}, "assets/a: 'utf-8' codec can't encode"),
        ({"assets/" + "a" * 300: "x"}, "assets/" + "a" * 300 + ": File name too long"),
    ],
)
def test_given_files_that_cannot_be_written_are_refused_before_the_agent_is_asked(
    given: Mapping[str, str], reason: str
) -> None:
    agent = _one_file()
    with pytest.raises(UsageError) as raised:
        _make(agent, options=MakeOptions(given=given))
    assert str(raised.value).startswith(f"the given files cannot be written: {reason}")
    assert tempfile.gettempdir() not in str(raised.value)
    assert agent.requests == []


def test_a_given_file_that_is_not_text_cannot_be_written() -> None:
    agent = _one_file()
    given = cast(Mapping[str, str], {"assets/a": 5})
    with pytest.raises(UsageError, match="the given files cannot be written: assets/a: data must"):
        _make(agent, options=MakeOptions(given=given))
    assert agent.requests == []


def test_the_same_file_given_with_two_paths_is_refused_before_the_agent_is_asked() -> None:
    agent = _one_file()
    options = MakeOptions(given={"assets/a": "x", "assets/./a": "y"})
    with pytest.raises(UsageError) as raised:
        _make(agent, options=options)
    assert str(raised.value) == "assets/./a: this file is given twice"
    assert agent.requests == []


def test_a_check_that_returns_one_string_is_a_type_error_as_it_is() -> None:
    agent = _one_file()
    ports = MakePorts(agent=agent, check=FakeCheck(cast(list[str], "one")))
    with pytest.raises(TypeError) as raised:
        _make(agent, ports=ports)
    assert str(raised.value) == "the check must return a sequence of problems, not one string"


def test_a_check_that_returns_an_empty_problem_is_a_value_error_as_it_is() -> None:
    agent = _one_file()
    ports = MakePorts(agent=agent, check=FakeCheck(["first", ""]))
    with pytest.raises(ValueError, match=r"^the check returned an empty problem$"):
        _make(agent, ports=ports)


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


def _rejected_problems(
    files: Mapping[str, str], given: Mapping[str, str] | None = None
) -> tuple[str, ...]:
    agent = FakeAgent([_answer(files)])
    options = MakeOptions(max_attempts=1, given=given or {})
    return _make(agent, options=options).result.attempts[0].problems


@pytest.mark.parametrize("second", ["scripts/./a.py", "scripts//a.py", "scripts/a.py/"])
def test_a_file_written_under_two_paths_is_rejected_on_the_second(second: str) -> None:
    problems = _rejected_problems({"scripts/a.py": "x", second: "y"})
    assert problems == (f"{second}: this file is written twice",)


def test_a_file_written_twice_goes_back_to_the_agent_joined_with_semicolons() -> None:
    agent = FakeAgent([_answer({"scripts/a.py": "x", "scripts/./a.py": "y", "./aipr.toml": ""})])
    _make(agent, options=MakeOptions(max_attempts=2))
    assert agent.prompts[1].endswith(
        "The previous attempt was rejected: scripts/./a.py: this file is written twice; "
        "./aipr.toml: path is not allowed"
    )


def test_a_path_with_a_backslash_is_rejected_with_the_slash_to_use() -> None:
    assert _rejected_problems({"scripts/lib\\a.py": "x"}) == (
        "scripts/lib\\a.py: write the path with /",
    )


def test_a_path_that_is_already_unsafe_is_not_asked_for_a_slash() -> None:
    assert _rejected_problems({"assets/..\\x": "x"}) == (
        "assets/..\\x: path must be relative and stay inside the folder",
    )


def test_a_leading_dot_on_procedure_aip_is_still_not_allowed() -> None:
    assert _rejected_problems({"./procedure.aip": "x"}) == ("./procedure.aip: path is not allowed",)


@pytest.mark.parametrize(
    "paths", [("./procedure.aip", "procedure.aip"), ("procedure.aip", "./procedure.aip")]
)
def test_a_path_that_is_rejected_does_not_count_as_written(paths: tuple[str, str]) -> None:
    assert _rejected_problems(dict.fromkeys(paths, "x")) == (
        "./procedure.aip: path is not allowed",
    )


def test_the_check_and_the_result_see_each_file_under_its_plain_path() -> None:
    agent = FakeAgent([_answer({"procedure.aip": "x", "./scripts//a.py": "y"})])
    check = FakeCheck([])
    outcome = _make(agent, ports=MakePorts(agent=agent, check=check))
    assert [list(c.files) for c in check.seen] == [["procedure.aip", "scripts/a.py"]]
    assert list(outcome.result.files) == ["procedure.aip", "scripts/a.py"]


def test_given_paths_are_plain_in_the_prompt_the_check_and_the_result() -> None:
    agent = _one_file()
    check = FakeCheck([])
    options = MakeOptions(given={"assets/./a": "g"})
    outcome = _make(agent, options=options, ports=MakePorts(agent=agent, check=check))
    assert [list(c.files) for c in check.seen] == [["assets/a", "procedure.aip"]]
    assert list(outcome.result.files) == ["assets/a", "procedure.aip"]
    assert agent.prompts[0].endswith("leave them out of your answer: assets/a")


def test_a_given_path_with_a_backslash_is_a_usage_error() -> None:
    agent = _one_file()
    with pytest.raises(UsageError) as raised:
        _make(agent, options=MakeOptions(given={"assets/lib\\a": "g"}))
    assert str(raised.value) == "assets/lib\\a: write the path with /"
    assert agent.requests == []


def test_an_answer_that_names_a_given_file_under_another_spelling_is_rejected() -> None:
    problems = _rejected_problems({"assets/./a": "x"}, given={"assets/a": "g"})
    assert problems == ("assets/./a: this file is given",)


class BrokenCheck:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def problems(self, _candidate: MakeCandidate) -> Sequence[str]:
        raise self.error


@pytest.mark.parametrize(
    "error",
    [TypeError("not a sequence"), ValueError("empty"), RuntimeError("rules not loaded")],
)
def test_an_error_while_judging_is_told_to_the_observer_and_raised_as_it_is(
    error: Exception,
) -> None:
    agent = _one_file()
    told = Told()
    ports = MakePorts(agent=agent, check=BrokenCheck(error), observer=told)
    with pytest.raises(type(error)) as raised:
        _make(agent, ports=ports)
    assert raised.value is error
    assert told.attempts == [
        MakeAttempt(
            number=1,
            problems=(f"the answer could not be judged: {type(error).__name__}: {error}",),
            usage=Usage(input_tokens=1),
            answered=True,
        )
    ]


def test_a_normal_rejection_is_told_once_and_does_not_raise() -> None:
    agent = _one_file()
    told = Told()
    ports = MakePorts(agent=agent, observer=told)
    _make(agent, read=_refuses("bad"), options=MakeOptions(max_attempts=1), ports=ports)
    assert [attempt.problems for attempt in told.attempts] == [("bad",)]


def _given_toml(text: str) -> str:
    agent = _one_file()
    with pytest.raises(UsageError) as raised:
        _make(agent, options=MakeOptions(given={"aipr.toml": text}))
    assert agent.requests == []
    return str(raised.value)


def test_a_given_aipr_toml_with_the_wrong_shape_is_a_usage_error() -> None:
    with pytest.raises(ProcedureError) as expected:
        parse_config("steps = 1")
    assert _given_toml("steps = 1") == str(expected.value)


def test_a_given_aipr_toml_that_is_not_toml_is_a_usage_error() -> None:
    with pytest.raises(ProcedureError) as expected:
        parse_config("[steps")
    assert _given_toml("[steps") == str(expected.value)


def test_a_given_aipr_toml_with_carriage_returns_is_read_as_the_file_is() -> None:
    agent = _one_file()
    options = MakeOptions(given={"aipr.toml": '[steps.a]\r\nchecks = ["scripts/c.py"]\r'})
    assert _make(agent, options=options).result.status == "made"


def test_a_given_aipr_toml_that_names_a_missing_step_is_left_to_the_folder() -> None:
    agent = _one_file()
    options = MakeOptions(given={"aipr.toml": "[steps.nowhere]\nmax_attempts = 2\n"})
    assert _make(agent, options=options).result.status == "made"


def test_prompt_carries_description_and_context() -> None:
    prompt = build_prompt("Greet", ["ctx"], None)
    assert "Step: make" in prompt
    assert "Greet" in prompt
    assert "ctx" in prompt


def test_prompt_with_nothing_given_and_nothing_narrowed_has_no_extra_line() -> None:
    assert "leave them out" not in build_prompt("Greet", [], None)
    assert "Write only here" not in build_prompt("Greet", [], None)


def test_write_files_creates_nested_folders(tmp_path: Path) -> None:
    write_files(tmp_path / "out", {"scripts/a.py": "print()"})
    assert (tmp_path / "out" / "scripts" / "a.py").read_text(encoding="utf-8") == "print()"


def test_invalid_folder_reports_diagnostics() -> None:
    assert read_in_temp_dir({"procedure.aip": "garbage"}, _refuses("syntax_error")) == (
        "syntax_error"
    )


def test_a_valid_folder_gives_its_graph() -> None:
    assert read_in_temp_dir({"procedure.aip": "x"}, _accepts) == GRAPH


def test_files_that_cannot_be_written_are_a_rejection_not_a_crash() -> None:
    files = {"assets/a": "x", "assets/a/b": "y"}
    found = read_in_temp_dir(files, _accepts)
    assert isinstance(found, str)
    assert found.startswith("the files cannot be written: ")


def test_files_that_cannot_be_written_name_the_file_to_the_agent() -> None:
    found = read_in_temp_dir({"assets/a": "x", "assets/a/b": "y"}, _accepts)
    assert isinstance(found, str)
    assert re.fullmatch(
        r"the files cannot be written: \[Errno \d+\] File exists: '.*assets/a'", found
    )
