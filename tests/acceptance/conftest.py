"""Step definitions shared by every acceptance feature of aipr."""

import json
import re
import shlex
import shutil
import socket
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override

import pytest
from pytest_bdd import given, parsers, then, when

from aipr.cli import main

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

RESPONDER_SOURCE = """import json
import re
import sys
import time
from pathlib import Path

base = Path(sys.argv[1])
mode = sys.argv[2]
prompt = sys.stdin.read()
first_line = prompt.splitlines()[0] if prompt else ""
if mode == "judge":
    key = "judge"
elif first_line.startswith("Skill: "):
    key = "@skill"
    here = Path.cwd()
    held = sorted(path.relative_to(here).as_posix() for path in here.rglob("*") if path.is_file())
    with (base / "skill_folders.jsonl").open("a", encoding="utf-8") as record:
        record.write(json.dumps({"cwd": str(here), "files": held}) + "\\n")
else:
    found = re.search(r"^Step: (\\S+)", prompt, re.MULTILINE)
    key = found.group(1) if found else "unknown"
prompts = base / "prompts"
prompts.mkdir(parents=True, exist_ok=True)
index = len(list(prompts.glob(key + ".*.txt")))
(prompts / f"{key}.{index}.txt").write_text(prompt, encoding="utf-8")
pauses = base / "pauses.json"
if pauses.is_file():
    time.sleep(json.loads(pauses.read_text(encoding="utf-8")).get(key, 0))
config = json.loads((base / "config.json").read_text(encoding="utf-8"))
responses = config.get(key, [])
if not responses:
    sys.exit(1)
delay = base / "delay.txt"
if mode == "agent" and delay.is_file():
    clock = base / "clock.txt"
    now = int(clock.read_text(encoding="utf-8")) if clock.is_file() else 0
    clock.write_text(str(now + int(delay.read_text(encoding="utf-8"))), encoding="utf-8")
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
        self.delay = 0
        self.pauses: dict[str, int] = {}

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
        if self.delay:
            (self.base / "delay.txt").write_text(str(self.delay), encoding="utf-8")
        if self.pauses:
            (self.base / "pauses.json").write_text(json.dumps(self.pauses), encoding="utf-8")

    def set_pause(self, step: str, seconds: int) -> None:
        self.pauses[self._key(step)] = seconds
        self._save()

    def set_delay(self, seconds: int) -> None:
        self.delay = seconds
        self._save()

    def fake_now(self) -> float:
        """The fake clock: 100 plus the seconds the answers have added so far."""
        counter = self.base / "clock.txt"
        elapsed = int(counter.read_text(encoding="utf-8")) if counter.is_file() else 0
        return 100.0 + elapsed

    def skill_folders(self) -> list[dict[str, object]]:
        """The cwd and files the skill prompts were answered in."""
        path = self.base / "skill_folders.jsonl"
        if not path.is_file():
            return []
        lines = path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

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


MODEL_PATH = "/v1/systemone"


class DecisionModel:
    """A decision model on 127.0.0.1 that records each request and replies as configured."""

    def __init__(self) -> None:
        self.requests: list[object] = []
        self.replies: list[tuple[int, str]] = []
        model = self

        class Handler(BaseHTTPRequestHandler):
            @override
            def log_message(self, format: str, *args: object) -> None:
                return None

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                if self.path == MODEL_PATH:
                    model.requests.append(_json_or_text(raw))
                    status, text = model.reply_for(len(model.requests))
                else:
                    status, text = 404, json.dumps({"error": "not found"})
                payload = text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}{MODEL_PATH}"

    def reply_for(self, number: int) -> tuple[int, str]:
        if not self.replies:
            return 500, json.dumps({"error": "no answer configured"})
        return self.replies[min(number, len(self.replies)) - 1]

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def _json_or_text(raw: str) -> object:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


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
    decision: DecisionModel | None = None

    def __post_init__(self) -> None:
        self.agent = Responder(self.root / ".harness" / "agent", "agent")
        self.judge = Responder(self.root / ".harness" / "judge", "judge")

    def decision_model(self) -> DecisionModel:
        if self.decision is None:
            self.monkeypatch.setenv("NO_PROXY", "127.0.0.1")
            self.monkeypatch.setenv("no_proxy", "127.0.0.1")
            self.decision = DecisionModel()
        return self.decision

    def expand(self, text: str) -> str:
        """Replace the model URL placeholders of a docstring."""
        if "TEST_MODEL_URL" in text:
            text = text.replace("TEST_MODEL_URL", self.decision_model().url)
        if "CLOSED_MODEL_URL" in text:
            closed = f"http://127.0.0.1:{_closed_port()}{MODEL_PATH}"
            text = text.replace("CLOSED_MODEL_URL", closed)
        return text

    def received_requests(self) -> list[object]:
        return self.decision.requests if self.decision else []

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
            path.write_text(self.expand(replaced), encoding="utf-8")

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
) -> Iterator[World]:
    current = World(root=tmp_path, monkeypatch=monkeypatch, capsys=capsys)
    yield current
    if current.decision is not None:
        current.decision.stop()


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


@given(parsers.re(r'^a directory "(?P<path>[^"]+)"$'))
def _empty_directory(world: World, path: str) -> None:
    (world.root / path).mkdir(parents=True)


@given(
    parsers.re(r'^a link "(?P<path>[^"]+)" to "(?P<target>[^"]+)", which does not exist$'),
)
def _dangling_link(world: World, path: str, target: str) -> None:
    link = world.root / path
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(world.root / target)


@given(
    parsers.re(
        r'^the folder "(?P<path>[^"]+)" is moved to "(?P<target>[^"]+)" '
        r"and linked from its old place$"
    ),
)
def _folder_moved_and_linked(world: World, path: str, target: str) -> None:
    destination = world.root / target
    destination.parent.mkdir(parents=True, exist_ok=True)
    origin = world.root / path
    origin.rename(destination)
    origin.symlink_to(destination, target_is_directory=True)


@given(parsers.re(r'^a link "(?P<path>[^"]+)" to the folder "(?P<target>[^"]+)"$'))
def _folder_link(world: World, path: str, target: str) -> None:
    link = world.root / path
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(world.root / target, target_is_directory=True)


@given(parsers.re(r'^a file "(?P<path>[^"]+)" encoded in Latin-1 with:$'))
def _latin_1_file(world: World, path: str, docstring: str) -> None:
    target = world.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((docstring + "\n").encode("latin-1"))


@given(
    parsers.re(r"^a script may run for (?P<seconds>\d+(?:\.\d+)?) seconds$"),
    converters={"seconds": float},
)
def _script_time(world: World, seconds: float) -> None:
    world.monkeypatch.setattr("aipr.adapters.processes.SCRIPT_TIMEOUT_SECONDS", seconds)


@given(
    parsers.re(r"^an agent may run for (?P<seconds>\d+(?:\.\d+)?) seconds$"),
    converters={"seconds": float},
)
def _agent_time(world: World, seconds: float) -> None:
    world.monkeypatch.setattr("aipr.adapters.processes.AGENT_TIMEOUT_SECONDS", seconds)


@given(
    parsers.re(
        r'^a test agent that takes (?P<seconds>\d+) seconds to answer step "(?P<step>[^"]+)"$'
    ),
    converters={"seconds": int},
)
def _agent_slow(world: World, seconds: int, step: str) -> None:
    world.agent.set_pause(step, seconds)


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


@given(parsers.re(r"^a test decision model that answers:$"))
def _decision_answers(world: World, docstring: str) -> None:
    world.decision_model().replies = [(200, docstring)]


@given(parsers.re(r"^a test decision model that answers in order:$"))
def _decision_answers_in_order(world: World, docstring: str) -> None:
    items = json.loads(docstring)
    world.decision_model().replies = [(200, json.dumps(item)) for item in items]


@given(parsers.re(r'^a test decision model that answers with status "(?P<status>\d+)":$'))
def _decision_answers_status(world: World, status: str, docstring: str) -> None:
    world.decision_model().replies = [(int(status), docstring)]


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
    assert matching[0].get(key) == json.loads(world.expand(docstring)), world.outcome.stdout


# ---------------------------------------------------------------- Then: decision model


@then(
    parsers.re(r"^the test decision model received (?P<count>\d+) requests?$"),
    converters={"count": int},
)
def _decision_received(world: World, count: int) -> None:
    assert len(world.received_requests()) == count


@then(
    parsers.re(r"^request (?P<number>\d+) to the test decision model is:$"),
    converters={"number": int},
)
def _decision_request_is(world: World, number: int, docstring: str) -> None:
    requests = world.received_requests()
    body = requests[number - 1] if 0 < number <= len(requests) else None
    assert body == json.loads(world.expand(docstring)), requests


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


@then(
    parsers.re(
        r"^prompt (?P<number>\d+) the test agent received for step "
        r'"(?P<step>[^"]+)" contains:$',
    ),
    converters={"number": int},
)
def _numbered_prompt_contains(world: World, number: int, step: str, docstring: str) -> None:
    world.selected_prompt = _nth_prompt(world.agent, step, number - 1)
    assert docstring in world.selected_prompt, world.selected_prompt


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


# ---------------------------------------------------------------- bench

SKILL_KEY = "@skill"


def _bench_argv(world: World, folder: str, inputs: str, options: str) -> list[str]:
    return [
        "bench",
        folder,
        "--inputs",
        inputs,
        "--agent-cmd",
        world.agent.command,
        "--runs-dir",
        str(world.runs_dir),
        *shlex.split(options),
    ]


def _value_at(world: World, path: str) -> object:
    value: object = world.stdout_object()
    for segment in path.split("."):
        if isinstance(value, dict) and segment in value:
            value = value[segment]
        elif isinstance(value, list) and segment.isdigit() and int(segment) < len(value):
            value = value[int(segment)]
        else:
            raise AssertionError(f"no value at {path!r} in {world.outcome.stdout!r}")
    return value


def _same(actual: object, expected: object) -> bool:
    return isinstance(actual, bool) == isinstance(expected, bool) and actual == expected


@given(
    parsers.re(r"^a test agent that (?:always )?answers the skill prompt (?:first )?with:$"),
)
def _skill_answers(world: World, docstring: str) -> None:
    world.last_agent_step = SKILL_KEY
    world.agent.set_responses(SKILL_KEY, [docstring])


@given(parsers.re(r"^the test agent takes (?P<seconds>\d+) seconds per answer$"))
def _agent_takes(world: World, seconds: str) -> None:
    world.agent.set_delay(int(seconds))
    world.monkeypatch.setattr("aipr.adapters.clock.monotonic", world.agent.fake_now)


@when(parsers.re(r'^I bench the procedure "(?P<name>[^"]+)" with inputs:$'))
def _bench(world: World, name: str, docstring: str) -> None:
    world.monkeypatch.setattr("aipr.adapters.clock.monotonic", world.agent.fake_now)
    world.invoke(_bench_argv(world, name, docstring, ""))


@when(
    parsers.re(r'^I bench the procedure "(?P<name>[^"]+)" with inputs and "(?P<options>[^"]+)":$'),
)
def _bench_with_options(world: World, name: str, options: str, docstring: str) -> None:
    world.monkeypatch.setattr("aipr.adapters.clock.monotonic", world.agent.fake_now)
    world.invoke(_bench_argv(world, name, docstring, options))


_JSON_SCALAR = r'true|false|null|-?\d+(?:\.\d+)?|"[^"]*"'


@then(parsers.re(rf'^the value at "(?P<path>[^"]+)" is (?P<value>{_JSON_SCALAR})$'))
def _value_is(world: World, path: str, value: str) -> None:
    assert _same(_value_at(world, path), json.loads(value)), world.outcome.stdout


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" is:$'))
def _value_is_object(world: World, path: str, docstring: str) -> None:
    assert _value_at(world, path) == json.loads(world.expand(docstring)), world.outcome.stdout


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" has no key "(?P<key>[^"]+)"$'))
def _value_lacks_key(world: World, path: str, key: str) -> None:
    value = _value_at(world, path)
    assert isinstance(value, dict), world.outcome.stdout
    assert key not in value, world.outcome.stdout


@then(parsers.re(r"^the runs folder holds (?P<count>\d+) run files$"), converters={"count": int})
def _runs_folder_holds(world: World, count: int) -> None:
    assert len(list(world.runs_dir.glob("*.json"))) == count


# ---------------------------------------------------------------- AIP record


@given(parsers.re(r'^the wall clock reads "(?P<first>[^"]+)", then "(?P<later>[^"]+)"$'))
def _wall_clock(world: World, first: str, later: str) -> None:
    readings = [datetime.fromisoformat(first)]
    later_reading = datetime.fromisoformat(later)

    def fake_now() -> datetime:
        return readings.pop(0) if readings else later_reading

    world.monkeypatch.setattr("aipr.adapters.clock.now", fake_now)


@given(parsers.re(r"^the wall clock reads, in turn:$"))
def _wall_clock_in_turn(world: World, docstring: str) -> None:
    readings = [
        datetime.fromisoformat(line.strip()) for line in docstring.splitlines() if line.strip()
    ]

    def fake_now() -> datetime:
        return readings.pop(0) if len(readings) > 1 else readings[0]

    world.monkeypatch.setattr("aipr.adapters.clock.now", fake_now)


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" is the program name of the test agent$'))
def _value_is_agent_program(world: World, path: str) -> None:
    expected = Path(shlex.split(world.agent.command)[0]).name
    assert _value_at(world, path) == expected, world.outcome.stdout


@when(parsers.re(r'^I read the AIP record of that run in "(?P<home>[^"]+)"$'))
def _read_record(world: World, home: str) -> None:
    path = world.root / home / "runs" / f"{world.run_id()}.json"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    world.outcome = Outcome(0, text, "")


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" is the id of that run$'))
def _value_is_run_id(world: World, path: str) -> None:
    expected = world.run_id()
    assert expected, "no run file was written"
    assert _value_at(world, path) == expected, world.outcome.stdout


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" is the real path of "(?P<folder>[^"]+)"$'))
def _value_is_real_path(world: World, path: str, folder: str) -> None:
    assert _value_at(world, path) == str((world.root / folder).resolve())


@then(parsers.re(r'^the value at "(?P<path>[^"]+)" is the real path of the working folder$'))
def _value_is_working_folder(world: World, path: str) -> None:
    assert _value_at(world, path) == str(world.root.resolve())


@then(
    parsers.re(r'^the value at "(?P<path>[^"]+)" has (?P<count>\d+) items$'),
    converters={"count": int},
)
def _value_has_items(world: World, path: str, count: int) -> None:
    value = _value_at(world, path)
    assert isinstance(value, list), world.outcome.stdout
    assert len(value) == count, world.outcome.stdout


@then(parsers.re(r'^no AIP record exists in "(?P<home>[^"]+)"$'))
def _no_record(world: World, home: str) -> None:
    runs = world.root / home / "runs"
    assert not runs.exists() or list(runs.glob("*.json")) == []


@then(
    parsers.re(r"^the test agent received the skill prompt (?P<count>\d+) times$"),
    converters={"count": int},
)
def _skill_prompt_count(world: World, count: int) -> None:
    assert len(world.agent.prompts(SKILL_KEY)) == count


@then(
    parsers.re(
        r'^the first skill prompt the test agent received contains "(?P<text>[^"]+)"$',
    )
)
def _skill_prompt_contains(world: World, text: str) -> None:
    world.selected_prompt = _nth_prompt(world.agent, SKILL_KEY, 0)
    assert text in world.selected_prompt


@then(parsers.re(r"^that prompt contains:$"))
def _that_prompt_contains_block(world: World, docstring: str) -> None:
    assert docstring in world.selected_prompt


@then(
    parsers.re(
        r"^the test agent answered the skill prompt in a folder that held "
        r'"(?P<held>[^"]+)"$',
    )
)
def _skill_folder_held(world: World, held: str) -> None:
    folders = world.agent.skill_folders()
    files = folders[0]["files"] if folders else []
    assert isinstance(files, list)
    assert ", ".join(str(name) for name in files) == held


@then("that folder no longer exists")
def _skill_folder_gone(world: World) -> None:
    folders = world.agent.skill_folders()
    assert folders, "the test agent never answered a skill prompt"
    assert not Path(str(folders[0]["cwd"])).exists()
