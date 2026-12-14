"""Step definitions shared by every acceptance feature of aipr."""

import json
import re
import shlex
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, then, when

from aipr.cli import main

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

RESPONDER_SOURCE = """import json
import re
import sys
from pathlib import Path

base = Path(sys.argv[1])
mode = sys.argv[2]
prompt = sys.stdin.read()
if mode == "judge":
    key = "judge"
else:
    found = re.search(r"^Step: (\\S+)", prompt, re.MULTILINE)
    key = found.group(1) if found else "unknown"
prompts = base / "prompts"
prompts.mkdir(parents=True, exist_ok=True)
index = len(list(prompts.glob(key + ".*.txt")))
(prompts / f"{key}.{index}.txt").write_text(prompt, encoding="utf-8")
config = json.loads((base / "config.json").read_text(encoding="utf-8"))
responses = config.get(key, [])
if not responses:
    sys.exit(1)
sys.stdout.write(responses[min(index, len(responses) - 1)])
"""

CHECK_SOURCE = """import json
import sys

payload = json.load(sys.stdin)
if len(payload["output"].get({key!r}, "")) > {limit}:
    print({reason!r})
    sys.exit(1)
"""

SCRIPT_SOURCE = """import sys
from pathlib import Path

record = Path({record!r})
record.parent.mkdir(parents=True, exist_ok=True)
record.write_text(sys.stdin.read(), encoding="utf-8")
{action}
"""


class Responder:
    """A scripted stand-in for an agent or a judge command, run as a real subprocess."""

    def __init__(self, base: Path, mode: str) -> None:
        self.base = base
        self.mode = mode
        self.responses: dict[str, list[str]] = {}

    def _key(self, step: str) -> str:
        return "judge" if self.mode == "judge" else step

    def set_responses(self, step: str, texts: list[str]) -> None:
        self.responses[self._key(step)] = texts
        self._save()

    def append_response(self, step: str, text: str) -> None:
        self.responses.setdefault(self._key(step), []).append(text)
        self._save()

    def _save(self) -> None:
        self.base.mkdir(parents=True, exist_ok=True)
        script = self.base.parent / "responder.py"
        script.write_text(RESPONDER_SOURCE, encoding="utf-8")
        (self.base / "config.json").write_text(json.dumps(self.responses), encoding="utf-8")

    @property
    def command(self) -> str:
        self._save()
        script = self.base.parent / "responder.py"
        return shlex.join([sys.executable, str(script), str(self.base), self.mode])

    def prompts(self, step: str) -> list[str]:
        found: list[str] = []
        key = self._key(step)
        while (path := self.base / "prompts" / f"{key}.{len(found)}.txt").is_file():
            found.append(path.read_text(encoding="utf-8"))
        return found

    def called_steps(self) -> set[str]:
        return {path.name.split(".")[0] for path in (self.base / "prompts").glob("*.txt")}


@dataclass(frozen=True)
class Outcome:
    code: int = -1
    stdout: str = ""
    stderr: str = ""

    @property
    def output(self) -> str:
        return self.stdout + self.stderr


@dataclass
class World:
    root: Path
    monkeypatch: pytest.MonkeyPatch
    capsys: pytest.CaptureFixture[str]
    agent: Responder = field(init=False)
    judge: Responder = field(init=False)
    outcome: Outcome = field(default_factory=Outcome)
    last_agent_step: str = ""
    selected_prompt: str = ""
    toml_sources: dict[Path, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.agent = Responder(self.root / ".harness" / "agent", "agent")
        self.judge = Responder(self.root / ".harness" / "judge", "judge")

    @property
    def runs_dir(self) -> Path:
        return self.root / ".runs"

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def record_path(self, script: str) -> Path:
        return self.root / ".harness" / "received" / (script.replace("/", "_") + ".json")

    def _materialise_judge(self) -> None:
        for path, source in self.toml_sources.items():
            replaced = source.replace('"TEST_JUDGE"', json.dumps(self.judge.command))
            path.write_text(replaced, encoding="utf-8")

    def invoke(self, argv: list[str]) -> Outcome:
        self._materialise_judge()
        self.monkeypatch.chdir(self.root)
        try:
            code = main(argv)
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 1
        except NotImplementedError:
            raise
        except Exception as error:
            # A traceback must never leave the CLI: report it as a crash the Then steps can see.
            print(f"unexpected {type(error).__name__}: {error}", file=sys.stderr)
            code = -1
        captured = self.capsys.readouterr()
        self.outcome = Outcome(code, captured.out, captured.err)
        return self.outcome

    def run_id(self) -> str:
        runs = sorted(self.runs_dir.glob("*.json"))
        return runs[0].stem if runs else ""

    def stdout_object(self) -> dict[str, object]:
        try:
            value = json.loads(self.outcome.stdout)
        except json.JSONDecodeError:
            value = None
        assert isinstance(value, dict), f"stdout is not a JSON object: {self.outcome.stdout!r}"
        return value


@pytest.fixture
def world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> World:
    return World(root=tmp_path, monkeypatch=monkeypatch, capsys=capsys)


def fixture_files(name: str) -> str:
    """The make fixture folder as the JSON answer an agent gives to `make`."""
    base = FIXTURES / "make" / name
    files = {
        path.relative_to(base).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(base.rglob("*"))
        if path.is_file()
    }
    return json.dumps({"files": files})


def _argv_of(command: str) -> list[str]:
    return shlex.split(command)


def _run_argv(world: World, folder: str, inputs: str, options: str) -> list[str]:
    return [
        "run",
        folder,
        "--inputs",
        inputs,
        "--agent-cmd",
        world.agent.command,
        "--runs-dir",
        str(world.runs_dir),
        *shlex.split(options),
    ]


def _make_argv(world: World, description: str, out: str, options: str) -> list[str]:
    return [
        "make",
        description,
        "--out",
        out,
        "--agent-cmd",
        world.agent.command,
        *shlex.split(options),
    ]


# ---------------------------------------------------------------- Given: files


@given(parsers.re(r'^a procedure folder "(?P<name>[^"]+)" with procedure\.aip:$'))
def _procedure_folder(world: World, name: str, docstring: str) -> None:
    world.write(f"{name}/procedure.aip", docstring + "\n")


@given(parsers.re(r'^the procedure "(?P<name>[^"]+)" has aipr\.toml:$'))
def _procedure_toml(world: World, name: str, docstring: str) -> None:
    path = world.write(f"{name}/aipr.toml", docstring + "\n")
    world.toml_sources[path] = docstring + "\n"


@given(
    parsers.re(
        r'^the procedure "(?P<name>[^"]+)" has a script "(?P<script>[^"]+)" '
        r"that prints (?P<printed>\{.*\})$"
    )
)
def _script_prints(world: World, name: str, script: str, printed: str) -> None:
    record = world.record_path(script)
    source = SCRIPT_SOURCE.format(record=str(record), action=f"print({printed!r})")
    world.write(f"{name}/{script}", source)


@given(
    parsers.re(
        r'^the procedure "(?P<name>[^"]+)" has a script "(?P<script>[^"]+)" '
        r"that exits with code (?P<code>\d+)$"
    ),
    converters={"code": int},
)
def _script_exits(world: World, name: str, script: str, code: int) -> None:
    record = world.record_path(script)
    source = SCRIPT_SOURCE.format(record=str(record), action=f"sys.exit({code})")
    world.write(f"{name}/{script}", source)


@given(
    parsers.re(
        r'^the procedure "(?P<name>[^"]+)" has a check "(?P<script>[^"]+)" '
        r'that fails with "(?P<reason>[^"]+)" when the output "(?P<key>[^"]+)" '
        r"has more than (?P<limit>\d+) characters$"
    ),
    converters={"limit": int},
)
def _check_script(world: World, name: str, script: str, reason: str, key: str, limit: int) -> None:
    world.write(f"{name}/{script}", CHECK_SOURCE.format(key=key, limit=limit, reason=reason))


@given(parsers.re(r'^a file "(?P<path>[^"]+)" with:$'))
def _plain_file(world: World, path: str, docstring: str) -> None:
    world.write(path, docstring + "\n")


@given(
    parsers.re(r'^the fixture procedure "(?P<name>[^"]+)" from the AIP repository$'),
)
def _fixture_procedure(world: World, name: str) -> None:
    shutil.copytree(FIXTURES / "aip" / name, world.root / name)


# ---------------------------------------------------------------- Given: agent


@given(parsers.re(r'^a test agent that answers step "(?P<step>[^"]+)" with:$'))
@given(parsers.re(r'^the test agent answers step "(?P<step>[^"]+)" with:$'))
@given(parsers.re(r'^a test agent that always answers step "(?P<step>[^"]+)" with:$'))
@given(parsers.re(r'^a test agent that answers step "(?P<step>[^"]+)" first with:$'))
def _agent_answers(world: World, step: str, docstring: str) -> None:
    world.last_agent_step = step
    world.agent.set_responses(step, [docstring])


@given(
    parsers.re(
        r'^a test agent that (?:always )?answers step "(?P<step>[^"]+)" '
        r'(?:first )?with the files of fixture "(?P<name>[^"]+)"$'
    )
)
def _agent_answers_files(world: World, step: str, name: str) -> None:
    world.last_agent_step = step
    world.agent.set_responses(step, [fixture_files(name)])


@given(parsers.re(r"^then with:$"))
def _agent_then(world: World, docstring: str) -> None:
    world.agent.append_response(world.last_agent_step, docstring)


@given(parsers.re(r'^then with the files of fixture "(?P<name>[^"]+)"$'))
def _agent_then_files(world: World, name: str) -> None:
    world.agent.append_response(world.last_agent_step, fixture_files(name))


@given(parsers.re(r"^a test judge that answers(?: first)?:$"))
def _judge_answers(world: World, docstring: str) -> None:
    world.judge.set_responses("judge", [docstring])


@given(parsers.re(r"^then answers:$"))
def _judge_then(world: World, docstring: str) -> None:
    world.judge.append_response("judge", docstring)


@given(
    parsers.re(
        r'^I have run the procedure "(?P<name>[^"]+)" with inputs:$',
    )
)
def _have_run(world: World, name: str, docstring: str) -> None:
    world.invoke(_run_argv(world, name, docstring, ""))


@given(
    parsers.re(
        r'^I have run the procedure "(?P<name>[^"]+)" with inputs and "(?P<options>[^"]+)":$',
    )
)
def _have_run_with_options(world: World, name: str, options: str, docstring: str) -> None:
    world.invoke(_run_argv(world, name, docstring, options))


# ---------------------------------------------------------------- When


@when(parsers.re(r'^I run "aipr (?P<command>[^"]+)"$'))
def _run_aipr(world: World, command: str) -> None:
    world.invoke(_argv_of(command))


@when(parsers.re(r'^I run the procedure "(?P<name>[^"]+)" with inputs:$'))
def _run_procedure(world: World, name: str, docstring: str) -> None:
    world.invoke(_run_argv(world, name, docstring, ""))


@when(
    parsers.re(
        r'^I run the procedure "(?P<name>[^"]+)" with inputs and "(?P<options>[^"]+)":$',
    )
)
def _run_procedure_with_options(world: World, name: str, options: str, docstring: str) -> None:
    world.invoke(_run_argv(world, name, docstring, options))


@when(
    parsers.re(
        r'^I run make with the description "(?P<description>[^"]+)" into "(?P<out>[^"]+)"$',
    )
)
def _run_make(world: World, description: str, out: str) -> None:
    world.invoke(_make_argv(world, description, out, ""))


@when(
    parsers.re(
        r'^I run make with "(?P<options>[^"]+)", the description "(?P<description>[^"]+)" '
        r'into "(?P<out>[^"]+)"$',
    )
)
def _run_make_with_options(world: World, options: str, description: str, out: str) -> None:
    world.invoke(_make_argv(world, description, out, options))


def _trace_argv(world: World, *extra: str) -> list[str]:
    return ["trace", world.run_id(), "--runs-dir", str(world.runs_dir), *extra]


@when("I trace that run")
def _trace_run(world: World) -> None:
    world.invoke(_trace_argv(world))


@when(parsers.re(r'^I trace step "(?P<step>[^"]+)" of that run$'))
def _trace_step(world: World, step: str) -> None:
    world.invoke(_trace_argv(world, "--step", step))


@when("I get the JSON trace of that run")
def _trace_json(world: World) -> None:
    world.invoke(_trace_argv(world, "--json"))


# ---------------------------------------------------------------- Then: output


@then(parsers.re(r"^the exit code is (?P<code>\d+)$"), converters={"code": int})
def _exit_code(world: World, code: int) -> None:
    assert world.outcome.code == code, world.outcome.output


@then(
    parsers.re(r'^running "aipr (?P<command>[^"]+)" exits with code (?P<code>\d+)$'),
    converters={"code": int},
)
def _running_exits(world: World, command: str, code: int) -> None:
    outcome = world.invoke(_argv_of(command))
    assert outcome.code == code, outcome.output


@then(parsers.re(r'^the output contains "(?P<text>[^"]+)"$'))
def _output_contains(world: World, text: str) -> None:
    assert text in world.outcome.output, world.outcome.output


@then(parsers.re(r'^the output contains the line "(?P<line>[^"]+)"$'))
def _output_has_line(world: World, line: str) -> None:
    lines = [entry.strip() for entry in world.outcome.output.splitlines()]
    assert line in lines, world.outcome.output


@then("the output contains these lines, one after another:")
def _output_has_lines_in_sequence(world: World, docstring: str) -> None:
    expected = [entry.strip() for entry in docstring.splitlines()]
    actual = [entry.strip() for entry in world.outcome.output.splitlines()]
    windows = [actual[start : start + len(expected)] for start in range(len(actual))]
    assert expected in windows, world.outcome.output


@then(parsers.re(r'^the output does not contain "(?P<text>[^"]+)"$'))
def _output_lacks(world: World, text: str) -> None:
    assert text not in world.outcome.output, world.outcome.output


@then(parsers.re(r'^the output starts with "(?P<text>[^"]+)"$'))
def _output_starts(world: World, text: str) -> None:
    assert world.outcome.stdout.lstrip().startswith(text), world.outcome.stdout


@then(
    parsers.re(
        r'^the output lists the steps "(?P<steps>[^"]+)" in that order$',
    )
)
def _output_lists_steps(world: World, steps: str) -> None:
    pattern = re.compile(r"^(\S+)\s+(?:start|agent|script|route|end)\s+(?:ok|failed)\b")
    listed = [
        match.group(1)
        for line in world.outcome.stdout.splitlines()
        if (match := pattern.match(line.strip()))
    ]
    assert listed == steps.split(", "), world.outcome.stdout


# ---------------------------------------------------------------- Then: JSON


@then(parsers.re(r'^the output is a JSON object whose "(?P<key>[^"]+)" is true$'))
def _json_true(world: World, key: str) -> None:
    assert world.stdout_object().get(key) is True, world.outcome.stdout


@then(parsers.re(r'^the output is a JSON object whose "(?P<key>[^"]+)" is false$'))
def _json_false(world: World, key: str) -> None:
    assert world.stdout_object().get(key) is False, world.outcome.stdout


@then(parsers.re(r'^the output is a JSON object whose "(?P<key>[^"]+)" is "(?P<value>[^"]+)"$'))
def _json_text(world: World, key: str, value: str) -> None:
    assert world.stdout_object().get(key) == value, world.outcome.stdout


@then(parsers.re(r'^its "(?P<key>[^"]+)" is "(?P<value>[^"]+)"$'))
def _its_text(world: World, key: str, value: str) -> None:
    assert world.stdout_object().get(key) == value, world.outcome.stdout


@then(parsers.re(r'^its "(?P<key>[^"]+)" is:$'))
def _its_object(world: World, key: str, docstring: str) -> None:
    assert world.stdout_object().get(key) == json.loads(docstring), world.outcome.stdout


@then(parsers.re(r'^the output is a JSON object without the key "(?P<key>[^"]+)"$'))
def _json_without_key(world: World, key: str) -> None:
    assert key not in world.stdout_object(), world.outcome.stdout


@then(parsers.re(r'^its "(?P<key>[^"]+)" has the key "(?P<member>[^"]+)"$'))
def _its_has_key(world: World, key: str, member: str) -> None:
    value = world.stdout_object().get(key)
    assert isinstance(value, dict), world.outcome.stdout
    assert member in value, world.outcome.stdout


@then(
    parsers.re(
        r'^its "(?P<key>[^"]+)" include one with "(?P<field>[^"]+)" "(?P<value>[^"]+)" '
        r'and "(?P<other>[^"]+)" "(?P<other_value>[^"]+)"$',
    )
)
def _its_includes(
    world: World, key: str, field: str, value: str, other: str, other_value: str
) -> None:
    entries = world.stdout_object().get(key)
    assert isinstance(entries, list), world.outcome.stdout
    assert any(
        isinstance(entry, dict) and entry.get(field) == value and entry.get(other) == other_value
        for entry in entries
    ), world.outcome.stdout


@then(parsers.re(r'^the trace entry of step "(?P<step>[^"]+)" has "(?P<key>[^"]+)":$'))
def _trace_entry_has(world: World, step: str, key: str, docstring: str) -> None:
    entries = world.stdout_object().get("trace")
    assert isinstance(entries, list), world.outcome.stdout
    matching = [entry for entry in entries if isinstance(entry, dict) and entry.get("step") == step]
    assert matching, world.outcome.stdout
    assert matching[0].get(key) == json.loads(docstring), world.outcome.stdout


# ---------------------------------------------------------------- Then: agent, judge


@then(
    parsers.re(
        r'^the test agent was called (?P<count>\d+) times for step "(?P<step>[^"]+)"$',
    ),
    converters={"count": int},
)
def _agent_called(world: World, count: int, step: str) -> None:
    assert len(world.agent.prompts(step)) == count


@then(parsers.re(r'^the test agent was called only for step "(?P<step>[^"]+)"$'))
def _agent_called_only(world: World, step: str) -> None:
    assert world.agent.called_steps() == {step}


@then("the test agent was never called")
def _agent_never_called(world: World) -> None:
    assert world.agent.called_steps() == set()


@then(parsers.re(r"^the test judge was called (?P<count>\d+) times$"), converters={"count": int})
def _judge_called(world: World, count: int) -> None:
    assert len(world.judge.prompts("judge")) == count


def _nth_prompt(responder: Responder, step: str, index: int) -> str:
    prompts = responder.prompts(step)
    return prompts[index] if index < len(prompts) else ""


@then(
    parsers.re(
        r'^the prompt the test agent received for step "(?P<step>[^"]+)" '
        r'contains "(?P<text>[^"]+)"$',
    )
)
def _agent_prompt_contains(world: World, step: str, text: str) -> None:
    world.selected_prompt = _nth_prompt(world.agent, step, 0)
    assert text in world.selected_prompt


@then(
    parsers.re(
        r'^the second prompt for step "(?P<step>[^"]+)" contains "(?P<text>[^"]+)"$',
    )
)
def _second_prompt_contains(world: World, step: str, text: str) -> None:
    world.selected_prompt = _nth_prompt(world.agent, step, 1)
    assert text in world.selected_prompt


@then(parsers.re(r'^the prompt the test judge received contains "(?P<text>[^"]+)"$'))
def _judge_prompt_contains(world: World, text: str) -> None:
    world.selected_prompt = _nth_prompt(world.judge, "judge", 0)
    assert text in world.selected_prompt


@then(parsers.re(r'^that prompt contains "(?P<text>[^"]+)"$'))
def _that_prompt_contains(world: World, text: str) -> None:
    assert text in world.selected_prompt


@then(parsers.re(r'^that prompt does not contain "(?P<text>[^"]+)"$'))
def _that_prompt_lacks(world: World, text: str) -> None:
    assert text not in world.selected_prompt


@then(
    parsers.re(
        r'^the script "(?P<script>[^"]+)" received a JSON object whose "(?P<key>[^"]+)" is:$',
    )
)
def _script_received(world: World, script: str, key: str, docstring: str) -> None:
    record = world.record_path(script)
    text = record.read_text(encoding="utf-8") if record.is_file() else ""
    try:
        received = json.loads(text)
    except json.JSONDecodeError:
        received = {}
    assert isinstance(received, dict), text
    assert received.get(key) == json.loads(docstring), text


# ---------------------------------------------------------------- Then: files


@then(parsers.re(r'^the folder "(?P<folder>[^"]+)" contains "(?P<name>[^"]+)"$'))
def _folder_contains(world: World, folder: str, name: str) -> None:
    assert (world.root / folder / name).is_file()


@then(parsers.re(r'^the folder "(?P<folder>[^"]+)" does not exist$'))
def _folder_absent(world: World, folder: str) -> None:
    assert not (world.root / folder).exists()


@then(
    parsers.re(
        r'^no file "(?P<name>[^"]+)" exists outside the folder "(?P<folder>[^"]+)"$',
    )
)
def _no_file_outside(world: World, name: str, folder: str) -> None:
    inside = world.root / folder
    stray = [path for path in world.root.rglob(name) if inside not in path.parents]
    assert stray == []
    assert not (world.root.parent / name).exists()


@then(parsers.re(r'^the file "(?P<path>[^"]+)" still contains "(?P<text>[^"]+)"$'))
def _file_still_contains(world: World, path: str, text: str) -> None:
    target = world.root / path
    content = target.read_text(encoding="utf-8") if target.is_file() else ""
    assert text in content
