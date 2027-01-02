"""Acceptance tests of features/examples.feature: every example through ports, right and wrong."""

import json
import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest
from pytest_bdd import parsers, scenario, then, when

from aipr import api, examples
from aipr.adapters import FileRunStore, SubprocessScripts, SystemClock

FEATURE = "../../features/examples.feature"


@scenario(FEATURE, "Every example ends as it says with the adapters of aipr")
def test_exa_001() -> None: ...


@scenario(
    FEATURE,
    "Together the examples have every kind of step, every gate, a pause and a run that fails",
)
def test_exa_002() -> None: ...


@scenario(FEATURE, "A script port that leaves out the arguments is seen in an example")
def test_exa_003() -> None: ...


@scenario(FEATURE, "A script port that does not find the files of the folder is seen in an example")
def test_exa_004() -> None: ...


@scenario(FEATURE, "A script port that reads the output as ASCII is seen in an example")
def test_exa_005() -> None: ...


@scenario(FEATURE, "A script port that mixes stderr with the output is seen in an example")
def test_exa_006() -> None: ...


@scenario(FEATURE, "A script port that says that every script went well is seen in an example")
def test_exa_007() -> None: ...


@scenario(FEATURE, "A script port that leaves out the exit code is seen in an example")
def test_exa_008() -> None: ...


@scenario(FEATURE, "A script port that leaves out what stderr says is seen in an example")
def test_exa_009() -> None: ...


@scenario(FEATURE, "A store that keeps only the first save is seen in the example that pauses")
def test_exa_010() -> None: ...


@scenario(
    FEATURE,
    "A store that never saves the answer to a pause is seen in the example that pauses",
)
def test_exa_011() -> None: ...


@scenario(
    FEATURE,
    "A store that saves the second answer to a pause too is seen in the example that pauses",
)
def test_exa_012() -> None: ...


@scenario(FEATURE, "A store that stops saving after the pause is seen in the example that pauses")
def test_exa_013() -> None: ...


@scenario(FEATURE, "The problem says how the run ended and how it had to")
def test_exa_014() -> None: ...


@scenario(FEATURE, "A question the example has no answer for ends the run with its cause")
def test_exa_015() -> None: ...


@scenario(FEATURE, "The examples end as they say whatever attempts the program gives a step")
def test_exa_016() -> None: ...


@scenario(FEATURE, "The examples end as they say where scripts do not use UTF-8 by themselves")
def test_exa_017() -> None: ...


type Scripts = Callable[[Path], api.ScriptPort]
type Spoil = Callable[[api.ScriptResult], api.ScriptResult]

SPOILED: dict[str, Spoil] = {
    "reads the output as ASCII": lambda it: replace(
        it, output=it.output.encode().decode("ascii", "replace")
    ),
    "mixes stderr with the output": lambda it: replace(it, output=it.stderr + it.output),
    "says that every script went well": lambda it: replace(it, ok=True),
    "leaves out the exit code": lambda it: replace(it, exit_code=0),
    "leaves out what stderr says": lambda it: replace(it, stderr=""),
}
SPOILED_ARGUMENTS: dict[str, Callable[[str], list[str]]] = {
    "leaves out the arguments": lambda _word: [],
    "does not find the files of the folder": lambda word: [word.replace("assets/", "lost/")],
}


@dataclass(frozen=True)
class WrongScripts:
    """The scripts of a folder, run with one mistake."""

    right: api.ScriptPort
    fault: str

    def interpreter_version(self) -> tuple[int, ...]:
        return self.right.interpreter_version()

    def run(
        self, script: str, payload: api.JsonObject, arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        spoil_word = SPOILED_ARGUMENTS.get(self.fault, lambda word: [word])
        words = [each for word in arguments for each in spoil_word(word)]
        result = self.right.run(script, payload, words)
        return SPOILED.get(self.fault, lambda it: it)(result)


@dataclass(frozen=True)
class Utf8Scripts:
    """A right port that sends text as UTF-8 to a Python whose own encoding is another."""

    folder: Path

    def interpreter_version(self) -> tuple[int, ...]:
        return sys.version_info[:3]

    def run(
        self, script: str, payload: api.JsonObject, arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        done = subprocess.run(
            [sys.executable, script, *arguments],
            cwd=self.folder,
            env={**os.environ, "PYTHONIOENCODING": "latin-1"},
            input=json.dumps(payload, ensure_ascii=False).encode(),
            capture_output=True,
            check=False,
        )
        return api.ScriptResult(
            ok=done.returncode == 0,
            output=done.stdout.decode(),
            exit_code=done.returncode,
            stderr=done.stderr.decode(),
        )


@dataclass
class MemoryStore:
    """Keeps the run files as text, with one mistake or none."""

    fault: str = ""
    saved: dict[str, str] = field(default_factory=dict)

    def read(self, run_id: str) -> api.JsonObject:
        record: api.JsonObject = json.loads(self.saved[run_id])
        return record

    def _stops(self, run_id: str) -> bool:
        if run_id not in self.saved:
            return False
        paused = self.read(run_id)["status"] == "paused"
        return self.fault == "keeps only the first save" or (
            self.fault == "stops saving after the pause" and paused
        )

    def save(self, run_id: str, record: api.JsonObject) -> None:
        if not self._stops(run_id):
            self.saved[run_id] = json.dumps(record)

    def save_if_paused(self, run_id: str, record: api.JsonObject, pause_id: int) -> bool:
        if self.fault == "never saves the answer to a pause":
            return False
        pause = self.read(run_id).get("pause")
        waits = isinstance(pause, dict) and pause["id"] == pause_id
        if not waits and self.fault != "saves the second answer to a pause too":
            return False
        self.save(run_id, record)
        return True


@dataclass(frozen=True)
class FileStore:
    """The store of aipr, and how a program reads what it saved."""

    folder: Path

    @property
    def port(self) -> FileRunStore:
        return FileRunStore(self.folder)

    def read(self, run_id: str) -> api.JsonObject:
        record: api.JsonObject = json.loads((self.folder / f"{run_id}.json").read_text("utf-8"))
        return record


def _load(example: examples.Example, folder: Path) -> api.LoadedProcedure:
    for path, text in example.files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text, encoding="utf-8")
    return api.load(folder)


def _ending(
    example: examples.Example,
    folder: Path,
    scripts: Scripts,
    store: api.RunStore,
    read: Callable[[str], api.JsonObject],
    max_attempts: int,
) -> tuple[str, ...]:
    """What is wrong with the example once it ran: its problems, or the error that stopped it."""
    agent = example.agent()
    ports = api.RunPorts(
        agent=agent,
        judge_for=lambda _text: agent,
        decisions=example.decisions(),
        scripts=scripts(folder),
        store=store,
        clock=SystemClock(),
    )
    options = api.RunOptions(run_id=example.name, max_attempts=max_attempts)
    loaded = _load(example, folder)
    result = api.run(loaded, example.inputs, ports, options)
    if example.pause_answers is None or result.pause is None:
        return example.problems(read(example.name))
    answers = api.PauseAnswers(pause_id=1, answers=example.pause_answers)
    waiting = read(example.name)
    try:
        api.resume(loaded, waiting, ports, options, answers)
    except api.UsageError as error:
        return (str(error),)
    problems = example.problems(read(example.name))
    try:
        api.resume(loaded, waiting, ports, options, answers)
    except api.UsageError:
        return problems
    return (*problems, "the same pause was answered twice")


type Endings = dict[str, tuple[str, ...]]


def _endings(
    tmp_path: Path,
    scripts: Scripts,
    store: api.RunStore,
    read: Callable[[str], api.JsonObject],
    max_attempts: int = 3,
) -> Endings:
    return {
        each.name: _ending(each, tmp_path / each.name, scripts, store, read, max_attempts)
        for each in examples.EXAMPLES
    }


@when("I run every example through the library with the adapters of aipr", target_fixture="endings")
def _run_right(tmp_path: Path) -> Endings:
    runs = tmp_path / "runs"
    runs.mkdir()
    store = FileStore(runs)
    return _endings(tmp_path, SubprocessScripts, store.port, store.read)


@when("I run every example through the library with at most 1 attempt", target_fixture="endings")
def _run_one_attempt(tmp_path: Path) -> Endings:
    store = MemoryStore()
    return _endings(tmp_path, SubprocessScripts, store, store.read, max_attempts=1)


@when(
    "I run every example through the library with scripts whose own encoding is not UTF-8",
    target_fixture="endings",
)
def _run_utf8(tmp_path: Path) -> Endings:
    store = MemoryStore()
    return _endings(tmp_path, Utf8Scripts, store, store.read)


@when(
    parsers.re(r"^I run every example through the library with a script port that (?P<fault>.+)$"),
    target_fixture="endings",
)
def _run_wrong_scripts(tmp_path: Path, fault: str) -> Endings:
    assert fault in SPOILED | SPOILED_ARGUMENTS
    store = MemoryStore()
    return _endings(
        tmp_path, lambda folder: WrongScripts(SubprocessScripts(folder), fault), store, store.read
    )


@when(
    parsers.re(r"^I run every example through the library with a store that (?P<fault>.+)$"),
    target_fixture="endings",
)
def _run_wrong_store(tmp_path: Path, fault: str) -> Endings:
    store = MemoryStore(fault)
    return _endings(tmp_path, SubprocessScripts, store, store.read)


@then("no example has problems")
def _none_has_problems(endings: Endings) -> None:
    assert endings == {each.name: () for each in examples.EXAMPLES}


@then(parsers.re(r'^the example "(?P<name>[^"]+)" has problems$'))
def _has_problems(endings: Endings, name: str) -> None:
    assert endings[name] != ()


@then(parsers.re(r'^the example "(?P<name>[^"]+)" ends with "(?P<problem>[^"]+)"$'))
def _ends_with(endings: Endings, name: str, problem: str) -> None:
    assert problem in "\n".join(endings[name])


@when("I load every example", target_fixture="nodes")
def _load_every(tmp_path: Path) -> list[api.JsonObject]:
    found: list[api.JsonObject] = []
    for example in examples.EXAMPLES:
        nodes = api.graph(_load(example, tmp_path / example.name))["nodes"]
        assert isinstance(nodes, list)
        found += [node for node in nodes if isinstance(node, dict)]
    return found


@then(parsers.re(r'^their steps are of the kinds "(?P<kinds>[^"]+)"$'))
def _kinds(nodes: list[api.JsonObject], kinds: str) -> None:
    assert {node["kind"] for node in nodes} == set(kinds.split(", "))


@then(parsers.re(r'^their agent steps have the gates "(?P<gates>[^"]+)"$'))
def _gates(nodes: list[api.JsonObject], gates: str) -> None:
    lists = [node["gates"] for node in nodes if "gates" in node]
    assert {gate for each in lists if isinstance(each, list) for gate in each} == set(
        gates.split(", ")
    )


@then("one of them pauses")
def _one_pauses(nodes: list[api.JsonObject]) -> None:
    assert any(node.get("pause") for node in nodes)
    assert any(each.pause_answers is not None for each in examples.EXAMPLES)


@then('one of them ends as "failed"')
def _one_fails() -> None:
    assert any(each.failure_message is not None for each in examples.EXAMPLES)


@when(
    parsers.re(
        r'^I ask the agent of the example "(?P<name>[^"]+)" about the step "(?P<step>[^"]+)"$'
    ),
    target_fixture="cause",
)
def _ask_about(name: str, step: str) -> str:
    example = next(each for each in examples.EXAMPLES if each.name == name)
    request = api.AgentRequest(prompt="", run_id="r", step=step, attempt=1)
    with pytest.raises(api.AgentUnavailableError) as raised:
        example.agent().ask(request)
    return raised.value.cause


@then(parsers.re(r'^the agent is unavailable with the cause "(?P<expected>[^"]+)"$'))
def _cause_is(cause: str, expected: str) -> None:
    assert cause == expected
