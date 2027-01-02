"""Step definitions shared by every acceptance feature of aipr."""

import json
import re
import shlex
import shutil
import socket
import sys
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from socketserver import ThreadingTCPServer
from typing import override

import pytest
from pytest_bdd import given, parsers, then, when

from aipr import api
from aipr.adapters.store import FileRunStore
from aipr.authoring.language_reference import LANGUAGE_REFERENCE
from aipr.cli import main

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

RESPONDER_SOURCE = """import json
import re
import sys
import time
from pathlib import Path
from socketserver import ThreadingTCPServer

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
from socketserver import ThreadingTCPServer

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

        # Not an HTTPServer: that one asks the network for its own name, which can hang on macOS.
        self.server = ThreadingTCPServer(("127.0.0.1", 0), Handler)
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
    run_file_before_resume: bytes = b""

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

    def run_file_path(self) -> Path:
        return self.runs_dir / f"{self.run_id()}.json"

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


def _agent_options(world: World, *, agent: bool) -> list[str]:
    """`--agent-cmd` with the test agent, or nothing when the scenario gives no agent."""
    return ["--agent-cmd", world.agent.command] if agent else []


def _run_argv(
    world: World, folder: str, inputs: str, options: str, *, agent: bool = True
) -> list[str]:
    return [
        "run",
        folder,
        "--inputs",
        inputs,
        *_agent_options(world, agent=agent),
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


def _resume_argv(world: World, folder: str, options: str, *, agent: bool = True) -> list[str]:
    return [
        "resume",
        folder,
        world.run_id(),
        *_agent_options(world, agent=agent),
        "--runs-dir",
        str(world.runs_dir),
        *shlex.split(options),
    ]


def _invoke_keeping_run_file(world: World, argv: list[str]) -> None:
    """Run the command, after keeping the bytes of the run file as it was."""
    path = world.run_file_path()
    world.run_file_before_resume = path.read_bytes() if path.is_file() else b""
    world.invoke(argv)


def _resume(world: World, folder: str, options: str) -> None:
    _invoke_keeping_run_file(world, _resume_argv(world, folder, options))


_WITHOUT_AGENT = r"(?P<bare>, without an agent,)?"
_WITH_OPTIONS = r'(?:, with "(?P<options>[^"]+)",)?'


@given(
    parsers.re(r'^I have run the procedure "(?P<name>[^"]+)" without an agent, with inputs:$'),
)
@when(parsers.re(r'^I run the procedure "(?P<name>[^"]+)" without an agent, with inputs:$'))
def _run_without_agent(world: World, name: str, docstring: str) -> None:
    world.invoke(_run_argv(world, name, docstring, "", agent=False))


def _answer_argv(
    world: World, folder: str, pause: str, answers: str, *, agent: bool, options: str
) -> list[str]:
    return [
        "resume",
        folder,
        world.run_id(),
        "--pause",
        pause,
        "--answers",
        answers,
        *_agent_options(world, agent=agent),
        "--runs-dir",
        str(world.runs_dir),
        *shlex.split(options),
    ]


def _answer(
    world: World, folder: str, pause: str, answers: str, bare: str | None, options: str | None
) -> None:
    argv = _answer_argv(world, folder, pause, answers, agent=bare is None, options=options or "")
    _invoke_keeping_run_file(world, argv)


@given(
    parsers.re(
        r"^I have answered pause (?P<pause>\d+) of that run of "
        rf'"(?P<folder>[^"]+)"{_WITHOUT_AGENT}{_WITH_OPTIONS} with:$'
    )
)
def _have_answered(
    world: World,
    pause: str,
    folder: str,
    docstring: str,
    bare: str | None,
    options: str | None,
) -> None:
    _answer(world, folder, pause, docstring, bare, options)


@when(
    parsers.re(
        r"^I answer pause (?P<pause>\d+) of that run of "
        rf'"(?P<folder>[^"]+)"{_WITHOUT_AGENT}{_WITH_OPTIONS} with:$'
    )
)
def _answer_pause(
    world: World,
    pause: str,
    folder: str,
    docstring: str,
    bare: str | None,
    options: str | None,
) -> None:
    _answer(world, folder, pause, docstring, bare, options)


@when("I cancel that run")
def _cancel_that_run(world: World) -> None:
    world.invoke(["cancel", world.run_id(), "--runs-dir", str(world.runs_dir)])


@given(parsers.re(r'^I have resumed that run of "(?P<folder>[^"]+)"$'))
@when(parsers.re(r'^I resume that run of "(?P<folder>[^"]+)"$'))
def _resume_that_run(world: World, folder: str) -> None:
    _resume(world, folder, "")


@when(parsers.re(r'^I resume that run of "(?P<folder>[^"]+)" without an agent$'))
def _resume_that_run_without_agent(world: World, folder: str) -> None:
    _invoke_keeping_run_file(world, _resume_argv(world, folder, "", agent=False))


@given(parsers.re(r'^I have resumed, with "(?P<options>[^"]+)", that run of "(?P<folder>[^"]+)"$'))
@when(parsers.re(r'^I resume, with "(?P<options>[^"]+)", that run of "(?P<folder>[^"]+)"$'))
def _resume_that_run_with_options(world: World, options: str, folder: str) -> None:
    _resume(world, folder, options)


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


@then(
    parsers.re(
        r"^the refused resume left the run file of that run as it was, "
        r'with status "(?P<status>[a-z]+)"$'
    )
)
def _refused_resume_left_run_file(world: World, status: str) -> None:
    path = world.run_file_path()
    assert world.outcome.code != 0, world.outcome.output
    assert path.is_file(), "the run file is gone"
    assert path.read_bytes() == world.run_file_before_resume
    held = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(held, dict), held
    assert held.get("status") == status, held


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


# ---------------------------------------------------------------- the library and its ports

ERROR_TYPES: dict[str, type[Exception]] = {"RuntimeError": RuntimeError}


@dataclass(frozen=True)
class Observed:
    """An event, with what the last saved run file said when the observer was told."""

    event: api.RunEvent
    last_step: object
    status: object


@dataclass
class Library:
    """What the in-memory ports of a scenario hold, and what the last call came to."""

    root: Path
    capsys: pytest.CaptureFixture[str]
    answers: dict[str, list[tuple[str, api.Usage | None]]] = field(default_factory=dict)
    asked: list[api.AgentRequest] = field(default_factory=list)
    saved: dict[str, api.JsonObject] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    first_questions: set[str] = field(default_factory=set)
    judge_reason: str | None = None
    judge_accepts: bool = False
    judge_usage: api.Usage | None = None
    judge_for_gives_none: bool = False
    decision_reply: str | None = None
    decision_urls: list[str] = field(default_factory=list)
    decision_bodies: list[api.JsonObject] = field(default_factory=list)
    store_fails_at: str | None = None
    raises_at: tuple[str, str] | None = None
    raises_once: bool = False
    barrier: threading.Barrier | None = None
    result: api.RunResult | None = None
    error: Exception | None = None
    loaded: api.LoadedProcedure | None = None
    thread_errors: dict[str, Exception] = field(default_factory=dict)
    script_rejections: dict[str, str] = field(default_factory=dict)
    script_errors: dict[str, str] = field(default_factory=dict)
    script_calls: dict[str, int] = field(default_factory=dict)
    unavailable_at: str | None = None
    observed: list[Observed] = field(default_factory=list)
    observer_raises: tuple[str, str, str] | None = None
    observer_raised: bool = False
    cancel_from_start: bool = False
    cancel_at_step: str | None = None
    cancel_asked: bool = False
    stopped_call: tuple[str, str] | None = None
    """The role and the step of the call the caller stops, once."""
    resumed_with: api.JsonObject | None = None
    resumed_before: api.JsonObject | None = None
    make_result: api.MakeResult | None = None
    make_given: dict[str, str] = field(default_factory=dict)
    make_writable: frozenset[str] | None = None
    make_unavailable: str | None = None
    make_cancel_after: int | None = None
    make_check_kind: str | None = None
    make_check_text: str = ""
    make_check_error: Exception | None = None
    make_checked: list[api.MakeCandidate] = field(default_factory=list)
    make_told: list[api.MakeAttempt] = field(default_factory=list)
    make_events: list[tuple[str, int]] = field(default_factory=list)
    paused: dict[str, api.JsonObject] = field(default_factory=dict)
    """The last run file each run had while it was paused."""
    store_only_saves: bool = False
    file_store: FileRunStore | None = None
    clock_readings: tuple[datetime, datetime] | None = None
    """What the clock reads when the run pauses and when it is answered."""

    @property
    def has_judge(self) -> bool:
        return self.judge_reason is not None or self.judge_accepts

    @property
    def has_cancellation(self) -> bool:
        return self.cancel_from_start or self.cancel_at_step is not None

    def stop_if_asked(self, request: api.AgentRequest) -> None:
        """Raise as a port does when the caller stops the call it has under way."""
        if self.stopped_call == (request.role, request.step):
            self.stopped_call = None
            raise api.CallCancelledError("stopped by the caller")


class LibraryAgent:
    """Answers each step from the table, in order, and repeats the last answer."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        library = self.library
        with library.lock:
            index = sum(
                1
                for earlier in library.asked
                if (earlier.run_id, earlier.step, earlier.role)
                == (request.run_id, request.step, "agent")
            )
            library.asked.append(request)
            first = request.run_id not in library.first_questions
            library.first_questions.add(request.run_id)
        if first and library.barrier is not None:
            library.barrier.wait()
        if library.raises_at is not None and library.raises_at[0] == request.step:
            text = library.raises_at[1]
            if library.raises_once:
                library.raises_at = None
            raise RuntimeError(text)
        library.stop_if_asked(request)
        if library.unavailable_at == request.step:
            raise api.AgentUnavailableError("gone")
        answers = library.answers.get(request.step)
        assert answers, f"the library agent has no answer for step {request.step}"
        text, usage = answers[min(index, len(answers) - 1)]
        return api.AgentReply(text=text, usage=usage)


class LibraryJudge:
    """Accepts every answer, or rejects the first one it is asked about, with its reason."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        with self.library.lock:
            first = all(earlier.role != "judge" for earlier in self.library.asked)
            self.library.asked.append(request)
        self.library.stop_if_asked(request)
        reason = self.library.judge_reason
        verdict = (
            {"pass": False, "reason": reason}
            if first and reason is not None
            else {"pass": True, "reason": "ok"}
        )
        return api.AgentReply(text=json.dumps(verdict), usage=self.library.judge_usage)


class LibraryStore:
    """Keeps a copy of every record saved, never the record the runner goes on changing."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def save(self, run_id: str, record: api.JsonObject) -> None:
        copy = json.loads(json.dumps(record))
        if (
            self.library.store_fails_at is not None
            and _last_step(copy) == self.library.store_fails_at
        ):
            raise api.StoreError(f"cannot save run {run_id}")
        with self.library.lock:
            self.library.saved[run_id] = copy
            if copy.get("status") == "paused":
                self.library.paused[run_id] = json.loads(json.dumps(copy))
        if self.library.file_store is not None:
            self.library.file_store.save(run_id, copy)

    def save_if_paused(self, run_id: str, record: api.JsonObject, pause_id: int) -> bool:
        """Save only while the last run file saved is still paused at that pause."""
        copy = json.loads(json.dumps(record))
        files = self.library.file_store
        if files is not None:
            accepted = files.save_if_paused(run_id, copy, pause_id)
            if accepted:
                with self.library.lock:
                    self.library.saved[run_id] = copy
            return accepted
        with self.library.lock:
            held = self.library.saved.get(run_id)
            pause = held.get("pause") if held is not None else None
            if held is None or held.get("status") != "paused" or not isinstance(pause, dict):
                return False
            if pause.get("id") != pause_id:
                return False
            self.library.saved[run_id] = copy
        return True


class SaveOnlyStore:
    """A store that can only save: it has no save_if_paused."""

    def __init__(self, library: Library) -> None:
        self.inner = LibraryStore(library)

    def save(self, run_id: str, record: api.JsonObject) -> None:
        self.inner.save(run_id, record)


def _event_name(event: api.RunEvent) -> str:
    """The class of an event as its name in a table: StepStarted is step_started."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", type(event).__name__).lower()


def _step_of(event: api.RunEvent) -> str:
    return "" if isinstance(event, api.RunFinished) else event.step


class LibraryObserver:
    """Keeps each event with what the last saved run file said at that moment."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def notify(self, event: api.RunEvent) -> None:
        library = self.library
        with library.lock:
            if isinstance(event, api.StepStarted) and event.step == library.cancel_at_step:
                library.cancel_asked = True
            record = library.saved.get(event.run_id)
            library.observed.append(
                Observed(
                    event=event,
                    last_step=_last_step(record) if record is not None else None,
                    status=record.get("status") if record is not None else None,
                )
            )
            raises = library.observer_raises
            raising = (
                raises is not None
                and not library.observer_raised
                and (raises[0], raises[1]) == (_event_name(event), _step_of(event))
            )
            if raising:
                library.observer_raised = True
        if raising and raises is not None:
            raise RuntimeError(raises[2])


class LibraryCancellation:
    """Asks for the stop from the start, or from the step_started of the step the scenario names."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def requested(self) -> bool:
        with self.library.lock:
            return self.library.cancel_from_start or self.library.cancel_asked


class LibraryScripts:
    """Rejects the first answer of each script the scenario names, accepts the next.

    A script the scenario says so raises, as a port that cannot run it would.
    """

    def __init__(self, library: Library) -> None:
        self.library = library

    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        if script in self.library.script_errors:
            raise api.AgentUnavailableError(self.library.script_errors[script])
        reason = self.library.script_rejections.get(script)
        if reason is None:
            raise AssertionError(f"the scenario says nothing about script {script}")
        with self.library.lock:
            before = self.library.script_calls.get(script, 0)
            self.library.script_calls[script] = before + 1
        if before == 0:
            return api.ScriptResult(ok=False, output=reason, exit_code=1)
        return api.ScriptResult(ok=True, output="")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class LibraryDecisions:
    """Gives the reply of the scenario to every request, and keeps the url and the body of each."""

    def __init__(self, library: Library, reply: str) -> None:
        self.library = library
        self.reply = reply

    def post(self, url: str, body: api.JsonObject) -> api.HttpReply:
        with self.library.lock:
            self.library.decision_urls.append(url)
            self.library.decision_bodies.append(body)
        return api.HttpReply(status=200, text=self.reply)


class LibraryClock:
    """Reads the fixed instant, or what the scenario says for a run and for an answer."""

    def __init__(self, library: Library, *, answering: bool) -> None:
        self.library = library
        self.answering = answering

    def now(self) -> datetime:
        readings = self.library.clock_readings
        if readings is None:
            return datetime(2026, 1, 2, tzinfo=UTC)
        return readings[1] if self.answering else readings[0]

    def monotonic(self) -> float:
        return 0.0


def _last_step(record: api.JsonObject) -> object:
    trace = record.get("trace")
    if isinstance(trace, list) and trace and isinstance(trace[-1], dict):
        return trace[-1].get("step")
    return None


@pytest.fixture
def library(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> Library:
    return Library(root=tmp_path, capsys=capsys)


def _store_of(library: Library) -> api.RunStore:
    """The store of the scenario: one that can only save, or one that can tell answers apart."""
    return SaveOnlyStore(library) if library.store_only_saves else LibraryStore(library)


def _ports(
    library: Library, *, judges: bool = True, decisions: bool = True, answering: bool = False
) -> api.RunPorts:
    judge = LibraryJudge(library) if library.has_judge else None
    gives_judges = judge is not None or library.judge_for_gives_none
    reply = library.decision_reply if decisions else None
    return api.RunPorts(
        agent=LibraryAgent(library),
        scripts=LibraryScripts(library),
        store=_store_of(library),
        clock=LibraryClock(library, answering=answering),
        decisions=LibraryDecisions(library, reply) if reply is not None else None,
        judge_for=(lambda _text: judge) if judges and gives_judges else None,
        observer=LibraryObserver(library),
        cancellation=LibraryCancellation(library) if library.has_cancellation else None,
    )


@contextmanager
def _error_kept(library: Library) -> Iterator[None]:
    """Keep what a call to the library raises, for the Then steps."""
    try:
        yield
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error


def _run(
    library: Library,
    name: str,
    run_id: str,
    inputs: str,
    *,
    judges: bool = True,
    decisions: bool = True,
    max_attempts: int = 3,
    reference_root: str | None = None,
    decision_model: api.DecisionModel | None = None,
) -> None:
    given_inputs = json.loads(inputs)
    ports = _ports(library, judges=judges, decisions=decisions)
    options = api.RunOptions(
        run_id=run_id,
        max_attempts=max_attempts,
        reference_root=reference_root,
        decision_model=decision_model,
    )
    with _error_kept(library):
        library.result = api.run(api.load(library.root / name), given_inputs, ports, options)


# ---------------------------------------------------------------- Given: the library


def _usage_of(cells: dict[str, str]) -> api.Usage | None:
    tokens = cells.get("input_tokens", "")
    cost = cells.get("cost_usd", "")
    if not tokens and not cost:
        return None
    return api.Usage(
        input_tokens=int(tokens) if tokens else None, cost_usd=float(cost) if cost else None
    )


def _answers_by_step(table: list[list[str]]) -> dict[str, list[tuple[str, api.Usage | None]]]:
    header, *rows = table
    answers: dict[str, list[tuple[str, api.Usage | None]]] = {}
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        answers.setdefault(cells["step"], []).append((cells["answer"], _usage_of(cells)))
    return answers


@given("a library agent that gives these answers:")
def _library_agent(library: Library, datatable: list[list[str]]) -> None:
    library.answers = _answers_by_step(datatable)


@given(
    parsers.re(
        r'^a library judge that rejects the first answer with "(?P<reason>[^"]+)" '
        r"and accepts the next$"
    )
)
def _library_judge(library: Library, reason: str) -> None:
    library.judge_reason = reason


@given(
    parsers.re(
        r"^a library judge that accepts every answer using (?P<tokens>\d+) input tokens "
        r"and an unknown cost$"
    )
)
def _library_judge_accepts(library: Library, tokens: str) -> None:
    library.judge_accepts = True
    library.judge_usage = api.Usage(input_tokens=int(tokens))


@given("a library judge_for that gives no judge")
def _library_judge_for_gives_none(library: Library) -> None:
    library.judge_for_gives_none = True


@given("a library decision port that answers:")
def _library_decisions(library: Library, docstring: str) -> None:
    library.decision_reply = docstring


@given(
    parsers.re(
        r'^the library agent first answers step "(?P<step>[^"]+)" with '
        r"(?P<count>\d+) opening brackets$"
    )
)
def _library_agent_answers_brackets(library: Library, step: str, count: str) -> None:
    _answer_first(library, step, "[" * int(count))


@given(
    parsers.re(
        r'^the library agent first answers step "(?P<step>[^"]+)" with '
        r"an extra key nested (?P<depth>\d+) deep$"
    )
)
def _library_agent_answers_nested(library: Library, step: str, depth: str) -> None:
    """The next answer of the step, a good one, with one more key."""
    good = library.answers[step][0][0]
    nested = "[" * int(depth) + "]" * int(depth)
    _answer_first(library, step, good.rstrip().removesuffix("}") + f', "extra": {nested}}}')


def _answer_first(library: Library, step: str, text: str) -> None:
    answers = library.answers.get(step)
    assert answers, f"the library agent has no answer for step {step} to give next"
    answers.insert(0, (text, None))


@given(parsers.re(r'^the library store fails when step "(?P<step>[^"]+)" is saved$'))
def _library_store_fails(library: Library, step: str) -> None:
    library.store_fails_at = step


@given(
    parsers.re(
        r'^the library agent raises RuntimeError "(?P<text>[^"]+)" at step "(?P<step>[^"]+)"$'
    )
)
def _library_agent_raises(library: Library, text: str, step: str) -> None:
    library.raises_at = (step, text)


@given(
    parsers.re(
        r'^the library agent raises RuntimeError "(?P<text>[^"]+)" the first time '
        r'at step "(?P<step>[^"]+)"$'
    )
)
def _library_agent_raises_once(library: Library, text: str, step: str) -> None:
    library.raises_at = (step, text)
    library.raises_once = True


@given(parsers.re(r'^the library agent is unavailable at step "(?P<step>[^"]+)"$'))
def _library_agent_unavailable(library: Library, step: str) -> None:
    library.unavailable_at = step


@given(parsers.re(r'^the run is cancelled while step "(?P<step>[^"]+)" runs$'))
def _cancelled_while_step_runs(library: Library, step: str) -> None:
    library.cancel_at_step = step


@given(
    parsers.re(
        r'^the caller stops the (?P<role>agent|judge) while it works at step "(?P<step>[^"]+)"$'
    )
)
def _caller_stops_call(library: Library, role: str, step: str) -> None:
    library.stopped_call = (role, step)


@given("the caller stops the agent while it makes")
def _caller_stops_make(library: Library) -> None:
    library.stopped_call = ("agent", "make")


@given("the run is cancelled from the start")
def _cancelled_from_start(library: Library) -> None:
    library.cancel_from_start = True


@given(
    parsers.re(
        r'^the library script "(?P<script>[^"]+)" rejects the first answer with '
        r'"(?P<reason>[^"]+)" and accepts the next$'
    )
)
def _library_script_rejects(library: Library, script: str, reason: str) -> None:
    library.script_rejections[script] = reason


@given(
    parsers.re(
        r'^the library script "(?P<script>[^"]+)" raises AgentUnavailableError '
        r'"(?P<text>[^"]+)"$'
    )
)
def _library_script_raises(library: Library, script: str, text: str) -> None:
    library.script_errors[script] = text


@given(
    parsers.re(
        r'^the library observer raises RuntimeError "(?P<text>[^"]+)" at '
        r'"(?P<event>[a-z_]+)" of step "(?P<step>[^"]+)"$'
    )
)
def _library_observer_raises(library: Library, text: str, event: str, step: str) -> None:
    library.observer_raises = (event, step, text)


@given("a library store that can only save")
def _library_store_only_saves(library: Library) -> None:
    library.store_only_saves = True


@given("the library store is the file store of aipr")
def _library_file_store(library: Library) -> None:
    store = FileRunStore(library.root / ".library-runs")
    store.prepare()
    library.file_store = store


@given(
    parsers.re(
        r'^the library clock reads "(?P<paused>[^"]+)" when the run pauses '
        r'and "(?P<answered>[^"]+)" when it is answered$'
    )
)
def _library_clock_reads(library: Library, paused: str, answered: str) -> None:
    library.clock_readings = (datetime.fromisoformat(paused), datetime.fromisoformat(answered))


# ---------------------------------------------------------------- When: the library


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_plain(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, with at most (?P<attempts>\d+) attempts, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_with_attempts(
    library: Library, name: str, attempts: str, run_id: str, docstring: str
) -> None:
    _run(library, name, run_id, docstring, max_attempts=int(attempts))


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, without judges, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_without_judges(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring, judges=False)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, without decisions, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_without_decisions(library: Library, name: str, run_id: str, docstring: str) -> None:
    _run(library, name, run_id, docstring, decisions=False)


_DECISION_MODEL = r'with the decision model "(?P<model>[^"]+)" at "(?P<url>[^"]*)"'


@when(
    parsers.re(
        rf'^I run "(?P<name>[^"]+)" through the library, {_DECISION_MODEL}, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_with_decision_model(
    library: Library, name: str, model: str, url: str, run_id: str, docstring: str
) -> None:
    given = api.DecisionModel(url=url, model=model)
    _run(library, name, run_id, docstring, decision_model=given)


@when(
    parsers.re(
        r'^I resume the run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library, '
        rf"{_DECISION_MODEL}$"
    )
)
def _resume_with_decision_model(
    library: Library, run_id: str, name: str, model: str, url: str
) -> None:
    given = api.DecisionModel(url=url, model=model)
    _resume_through_library(library, name, run_id, decision_model=given)


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library, with an empty reference root, '
        r'as run "(?P<run_id>[^"]+)" with inputs:$'
    )
)
def _run_with_empty_reference_root(
    library: Library, name: str, run_id: str, docstring: str
) -> None:
    _run(library, name, run_id, docstring, reference_root="")


def _resume_through_library(
    library: Library,
    name: str,
    run_id: str,
    *,
    options_run_id: str | None = None,
    judges: bool = True,
    cancelled_from_start: bool = False,
    answers: api.PauseAnswers | None = None,
    max_attempts: int = 3,
    as_paused: bool = False,
    decision_model: api.DecisionModel | None = None,
    interrupted: bool = False,
) -> None:
    """Resume with a copy of the last run file saved for `run_id`, whoever the options name.

    With answers, the run file may be the one the run had when it paused. One that was never
    saved is given as an empty one: the call is then the one to say what is wrong.
    """
    library.result = None
    library.error = None
    library.observed.clear()
    library.cancel_from_start = cancelled_from_start
    library.cancel_at_step = None
    library.cancel_asked = False
    saved = _file_to_give(library, run_id, answering=answers is not None, as_paused=as_paused)
    given_file: api.JsonObject = json.loads(json.dumps(saved))
    library.resumed_with = given_file
    library.resumed_before = json.loads(json.dumps(saved))
    ports = _ports(library, judges=judges, answering=True)
    options = api.RunOptions(
        run_id=options_run_id or run_id, max_attempts=max_attempts, decision_model=decision_model
    )
    with _error_kept(library):
        loaded = api.load(library.root / name)
        library.result = api.resume(
            loaded, given_file, ports, options, answers, interrupted=interrupted
        )


def _file_to_give(
    library: Library, run_id: str, *, answering: bool, as_paused: bool
) -> api.JsonObject:
    """The run file a caller gives: the last saved, or the one it had when it paused."""
    if as_paused:
        return library.paused.get(run_id, {})
    if answering:
        return _saved_run_file(library, run_id) or {}
    return _run_file(library, run_id)


def _answers_through_library(
    library: Library,
    name: str,
    run_id: str,
    pause: str,
    text: str,
    *,
    max_attempts: int = 3,
    as_paused: bool = False,
) -> None:
    given = json.loads(text)
    assert isinstance(given, dict), text
    _resume_through_library(
        library,
        name,
        run_id,
        answers=api.PauseAnswers(int(pause), given),
        max_attempts=max_attempts,
        as_paused=as_paused,
    )


@when(
    parsers.re(
        r"^I answer pause (?P<pause>\d+) of the run "
        r'"(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library with:$'
    )
)
def _answer_through_library(
    library: Library, pause: str, run_id: str, name: str, docstring: str
) -> None:
    _answers_through_library(library, name, run_id, pause, docstring)


@when(
    parsers.re(
        r"^I answer pause (?P<pause>\d+) of the run "
        r'"(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library, '
        r"with at most (?P<attempts>\d+) attempts, with:$"
    )
)
def _answer_through_library_with_attempts(
    library: Library, pause: str, run_id: str, name: str, attempts: str, docstring: str
) -> None:
    _answers_through_library(library, name, run_id, pause, docstring, max_attempts=int(attempts))


@when(
    parsers.re(
        r"^I answer pause (?P<pause>\d+) of the run "
        r'"(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library, '
        r"with the run file it had when it paused, with:$"
    )
)
def _answer_through_library_from_paused_file(
    library: Library, pause: str, run_id: str, name: str, docstring: str
) -> None:
    _answers_through_library(library, name, run_id, pause, docstring, as_paused=True)


def _cancel_through_library(library: Library, run_id: str, *, as_paused: bool) -> None:
    library.result = None
    library.error = None
    given_file = json.loads(
        json.dumps(_file_to_give(library, run_id, answering=True, as_paused=as_paused))
    )
    with _error_kept(library):
        library.result = api.cancel(given_file, _store_of(library))


@when(parsers.re(r'^I cancel the run "(?P<run_id>[^"]+)" through the library$'))
def _cancel_run_through_library(library: Library, run_id: str) -> None:
    _cancel_through_library(library, run_id, as_paused=False)


@when(
    parsers.re(
        r'^I cancel the run "(?P<run_id>[^"]+)" through the library, '
        r"with the run file it had when it paused$"
    )
)
def _cancel_run_from_paused_file(library: Library, run_id: str) -> None:
    _cancel_through_library(library, run_id, as_paused=True)


@when(
    parsers.re(
        r'^I resume the interrupted run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" '
        r"through the library$"
    )
)
def _resume_interrupted(library: Library, run_id: str, name: str) -> None:
    _resume_through_library(library, name, run_id, interrupted=True)


@when(
    parsers.re(r'^I resume the run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library$')
)
def _resume_run_through_library(library: Library, run_id: str, name: str) -> None:
    _resume_through_library(library, name, run_id)


@when(
    parsers.re(
        r'^I resume the run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library, '
        r"cancelled from the start$"
    )
)
def _resume_cancelled_from_start(library: Library, run_id: str, name: str) -> None:
    _resume_through_library(library, name, run_id, cancelled_from_start=True)


@when(
    parsers.re(
        r'^I resume the run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library, '
        r"without judges$"
    )
)
def _resume_without_judges(library: Library, run_id: str, name: str) -> None:
    _resume_through_library(library, name, run_id, judges=False)


@when(
    parsers.re(
        r'^I resume the run "(?P<run_id>[^"]+)" of "(?P<name>[^"]+)" through the library '
        r'as run "(?P<other>[^"]+)"$'
    )
)
def _resume_as_other_run(library: Library, run_id: str, name: str, other: str) -> None:
    _resume_through_library(library, name, run_id, options_run_id=other)


@when(parsers.re(r'^I load "(?P<name>[^"]+)" through the library$'))
def _load(library: Library, name: str) -> None:
    with _error_kept(library):
        library.loaded = api.load(library.root / name)


def _run_in_thread(
    library: Library,
    loaded: api.LoadedProcedure,
    ports: api.RunPorts,
    cells: dict[str, str],
) -> None:
    run_id = cells["run"]
    inputs: api.JsonObject = {key: value for key, value in cells.items() if key != "run"}
    try:
        api.run(loaded, inputs, ports, api.RunOptions(run_id=run_id))
    except Exception as error:
        with library.lock:
            library.thread_errors[run_id] = error


@when(
    parsers.re(
        r'^I run "(?P<name>[^"]+)" through the library in two threads with inputs:$',
    )
)
def _run_in_two_threads(library: Library, name: str, datatable: list[list[str]]) -> None:
    header, *rows = datatable
    try:
        loaded = api.load(library.root / name)
    except NotImplementedError:
        raise
    except Exception as error:
        library.error = error
        return
    library.barrier = threading.Barrier(2, timeout=5)
    ports = _ports(library)
    threads = [
        threading.Thread(
            target=_run_in_thread,
            args=(library, loaded, ports, dict(zip(header, row, strict=True))),
        )
        for row in rows
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=8)
    for error in library.thread_errors.values():
        if isinstance(error, NotImplementedError):
            raise error


# ---------------------------------------------------------------- Then: the library result


def _clean(library: Library) -> None:
    assert library.error is None, f"the call raised {library.error!r}"
    assert not library.thread_errors, f"a thread raised {library.thread_errors!r}"


def _result_of(library: Library) -> api.RunResult:
    _clean(library)
    assert library.result is not None, "the run returned no result"
    return library.result


def _failure_of(library: Library) -> api.RunFailure:
    failure = _result_of(library).failure
    assert failure is not None, "the run did not fail"
    return failure


@then(
    parsers.re(
        r'^the library result has status "(?P<status>[a-z]+)" and run id "(?P<run_id>[^"]+)"$'
    )
)
def _result_status(library: Library, status: str, run_id: str) -> None:
    result = _result_of(library)
    assert (result.status, result.run_id) == (status, run_id)


@then(parsers.re(r'^the library result holds "(?P<key>[^"]+)" with "(?P<value>[^"]+)"$'))
def _result_holds(library: Library, key: str, value: str) -> None:
    held = _result_of(library).result
    assert held is not None, "the run has no result"
    assert held.get(key) == value, held


@then(parsers.re(r'^the library result holds "(?P<key>[^"]+)":$'))
def _result_holds_json(library: Library, key: str, docstring: str) -> None:
    held = _result_of(library).result
    assert held is not None, "the run has no result"
    assert key in held, held
    assert held[key] == json.loads(docstring), held


@then("the library result has no failure")
def _result_has_no_failure(library: Library) -> None:
    assert _result_of(library).failure is None


@then(parsers.re(r'^the library failure has code "(?P<code>[a-z_]+)" and step "(?P<step>[^"]+)"$'))
def _failure_at_step(library: Library, code: str, step: str) -> None:
    failure = _failure_of(library)
    assert (failure.code, failure.step, failure.loop) == (code, step, None)


@then(parsers.re(r'^the library failure has code "(?P<code>[a-z_]+)" and loop "(?P<loop>[^"]+)"$'))
def _failure_at_loop(library: Library, code: str, loop: str) -> None:
    failure = _failure_of(library)
    assert (failure.code, failure.step, failure.loop) == (code, None, loop)


@then("nothing was printed")
def _nothing_printed(library: Library) -> None:
    captured = library.capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


# ---------------------------------------------------------------- Then: library errors


def _error_type(kind: str) -> type[Exception]:
    found = ERROR_TYPES.get(kind) or getattr(api, kind, None)
    assert isinstance(found, type), f"{kind} is not an error type of aipr.api"
    assert issubclass(found, Exception), f"{kind} is not an error type of aipr.api"
    return found


def _raised(library: Library, kind: str) -> Exception:
    assert library.error is not None, f"nothing was raised, the result is {library.result!r}"
    assert isinstance(library.error, _error_type(kind)), repr(library.error)
    return library.error


@then(parsers.re(r'^the library raises (?P<kind>[A-Za-z]+) containing "(?P<text>[^"]+)"$'))
def _raises_containing(library: Library, kind: str, text: str) -> None:
    assert text in str(_raised(library, kind))


@then(parsers.re(r"^the library raises (?P<kind>[A-Za-z]+)$"))
def _raises(library: Library, kind: str) -> None:
    _raised(library, kind)


def _described(items: object) -> list[tuple[object, ...]]:
    """What a diagnostic says, as a tuple, however the code spells it."""
    assert isinstance(items, tuple | list), repr(items)
    return [
        tuple(getattr(item, name, None) for name in ("severity", "code", "file", "line", "message"))
        for item in items
    ]


def _expected_diagnostics(table: list[list[str]]) -> list[tuple[object, ...]]:
    header, *rows = table
    expected: list[tuple[object, ...]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        line = int(cells["line"]) if cells["line"] else None
        expected.append(
            (cells["severity"], cells["code"], cells["file"] or None, line, cells["message"])
        )
    return expected


@then("the library raises ProcedureError with these diagnostics:")
def _raises_with_diagnostics(library: Library, datatable: list[list[str]]) -> None:
    error = _raised(library, "ProcedureError")
    assert isinstance(error, api.ProcedureError)
    assert _described(error.diagnostics) == _expected_diagnostics(datatable)


# ---------------------------------------------------------------- Then: what the ports saw


def _asked(library: Library) -> list[api.AgentRequest]:
    with library.lock:
        return list(library.asked)


def _agent_requests(library: Library, step: str) -> list[api.AgentRequest]:
    return [r for r in _asked(library) if r.step == step and r.role == "agent"]


def _first_agent_request(library: Library, step: str) -> api.AgentRequest:
    _clean(library)
    requests = _agent_requests(library, step)
    assert requests, f"the agent was never asked about step {step}"
    return requests[0]


@then("the library agent was not called")
def _agent_not_called(library: Library) -> None:
    assert _asked(library) == []


@then("the library store holds no run")
def _store_holds_no_run(library: Library) -> None:
    assert library.saved == {}


@then(parsers.re(r"^the library agent was asked (?P<count>\d+) times?$"))
def _agent_asked_times(library: Library, count: str) -> None:
    assert len([r for r in _asked(library) if r.role == "agent"]) == int(count)


@then(
    parsers.re(
        r"^the library decision port was asked (?P<count>\d+) times?, "
        r'at "(?P<url>[^"]+)"$'
    )
)
def _decisions_asked(library: Library, count: str, url: str) -> None:
    assert library.decision_urls == [url] * int(count)


@then(parsers.re(r'^the library decision port was sent model "(?P<model>[^"]+)" and state:$'))
def _decisions_sent(library: Library, model: str, docstring: str) -> None:
    sent = [(body.get("model"), body.get("state")) for body in library.decision_bodies]
    assert sent == [(model, json.loads(docstring))]


@then("the library agent and judge were asked, in order:")
def _asked_in_order(library: Library, datatable: list[list[str]]) -> None:
    _clean(library)
    header, *rows = datatable
    expected = [
        (cells["run"], cells["step"], int(cells["attempt"]), cells["role"])
        for cells in (dict(zip(header, row, strict=True)) for row in rows)
    ]
    assert [(r.run_id, r.step, r.attempt, r.role) for r in _asked(library)] == expected


@then(
    parsers.re(r'^the requests of step "(?P<step>[^"]+)" had these passes, in order:$'),
)
def _requests_had_passes(library: Library, step: str, datatable: list[list[str]]) -> None:
    _clean(library)
    _header, *rows = datatable
    expected = [row[0] for row in rows]
    actual = [
        ", ".join(f"{each.loop} {each.number}" for each in request.passes)
        for request in _agent_requests(library, step)
    ]
    assert actual == expected


@then(
    parsers.re(r'^the request of step "(?P<step>[^"]+)" has the reference "(?P<path>[^"]+)"$'),
)
def _request_has_reference(library: Library, step: str, path: str) -> None:
    request = _first_agent_request(library, step)
    assert path in [reference.path for reference in request.references]


@then(parsers.re(r'^the prompt of step "(?P<step>[^"]+)" has the line:$'))
def _prompt_has_line(library: Library, step: str, docstring: str) -> None:
    request = _first_agent_request(library, step)
    assert docstring in request.prompt.splitlines(), request.prompt


# ---------------------------------------------------------------- Then: the library run file


def _saved_run_file(library: Library, run_id: str) -> api.JsonObject | None:
    """The last run file saved for the run, from the file store when the scenario has one."""
    files = library.file_store
    if files is not None:
        path = files.directory / f"{run_id}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    with library.lock:
        return library.saved.get(run_id)


def _run_file(library: Library, run_id: str) -> api.JsonObject:
    assert not library.thread_errors, f"a thread raised {library.thread_errors!r}"
    record = _saved_run_file(library, run_id)
    assert record is not None, f"no run file was saved for {run_id}"
    return record


def _same_json(actual: object, expected: object) -> bool:
    return type(actual) is type(expected) and actual == expected


@then(parsers.re(r'^the run file of "(?P<run_id>[^"]+)" has status "(?P<status>[a-z]+)"$'))
def _run_file_status(library: Library, run_id: str, status: str) -> None:
    assert _run_file(library, run_id).get("status") == status


@then(
    parsers.re(
        r'^the state in the run file of "(?P<run_id>[^"]+)" holds "(?P<key>[^"]+)" '
        r'with "(?P<value>[^"]+)"$'
    )
)
def _run_file_state(library: Library, run_id: str, key: str, value: str) -> None:
    state = _run_file(library, run_id).get("state")
    assert isinstance(state, dict), state
    assert state.get(key) == value, state


@then(
    parsers.re(
        r'^the run file of "(?P<run_id>[^"]+)" has "(?P<key>[^"]+)" with (?P<value>'
        + _JSON_SCALAR
        + r")$"
    )
)
def _run_file_has(library: Library, run_id: str, key: str, value: str) -> None:
    held = _run_file(library, run_id)
    assert key in held, held
    assert _same_json(held[key], json.loads(value)), held[key]


@then(parsers.re(r'^the run file of "(?P<run_id>[^"]+)" has no "(?P<key>[^"]+)"$'))
def _run_file_lacks(library: Library, run_id: str, key: str) -> None:
    held = _run_file(library, run_id)
    assert key not in held, held


@then(parsers.re(r'^the run file of "(?P<run_id>[^"]+)" has no steps$'))
def _run_file_has_no_steps(library: Library, run_id: str) -> None:
    assert _run_file(library, run_id).get("trace") == []


@then(
    parsers.re(
        r'^step "(?P<step>[^"]+)" in the run file of "(?P<run_id>[^"]+)" '
        r'has status "(?P<status>[a-z]+)" and (?P<count>\d+) attempts?$'
    )
)
def _run_file_step_status(
    library: Library, step: str, run_id: str, status: str, count: str
) -> None:
    trace = _run_file(library, run_id).get("trace")
    entries = (
        [entry for entry in trace if isinstance(entry, dict) and entry.get("step") == step]
        if isinstance(trace, list)
        else []
    )
    assert entries, f"the run file has no entry for step {step}: {trace!r}"
    assert (entries[0].get("status"), entries[0].get("attempts")) == (status, int(count))


@then(parsers.re(r'^the steps in the run file of "(?P<run_id>[^"]+)" are "(?P<steps>[^"]+)"$'))
def _run_file_steps(library: Library, run_id: str, steps: str) -> None:
    trace = _run_file(library, run_id).get("trace")
    assert isinstance(trace, list), trace
    names = [entry.get("step") for entry in trace if isinstance(entry, dict)]
    assert names == steps.split(", ")


@then(
    parsers.re(
        r'^the run file given to resume is as it was, with status "(?P<status>[a-z]+)" '
        r"and (?P<count>\d+) trace entries$"
    )
)
def _run_file_given_to_resume(library: Library, status: str, count: str) -> None:
    given_file = library.resumed_with
    assert given_file is not None, "resume was never called"
    assert given_file == library.resumed_before
    assert given_file.get("status") == status, given_file
    trace = given_file.get("trace")
    assert isinstance(trace, list), given_file
    assert len(trace) == int(count)


@then(parsers.re(r'^the run file of "(?P<run_id>[^"]+)" was resumed from:$'))
def _run_file_resumed_from(library: Library, run_id: str, docstring: str) -> None:
    assert _run_file(library, run_id).get("resumes") == json.loads(docstring)


# ---------------------------------------------------------------- Then: pauses through the library


def _pause_of(library: Library) -> api.JsonObject:
    pause = _result_of(library).pause
    assert pause is not None, "the run did not pause"
    return pause


def _passes_text(listed: object) -> str:
    """The passes of a task or of a trace entry as a table writes them: `loop n, loop n`."""
    assert isinstance(listed, list), repr(listed)
    assert all(isinstance(each, dict) for each in listed), repr(listed)
    return ", ".join(f"{each.get('loop')} {each.get('pass')}" for each in listed)


def _assert_task_cells(task: object, cells: dict[str, str]) -> None:
    assert isinstance(task, dict), repr(task)
    if "index" in cells:
        assert task.get("index") == int(cells["index"]), task
    if "passes" in cells:
        assert _passes_text(task.get("passes")) == cells["passes"], task
    if "prompt" in cells:
        assert task.get("prompt") == cells["prompt"], task
    if "state" in cells:
        assert task.get("state") == json.loads(cells["state"]), task


@then("the pause of the library result has these tasks, in order:")
def _pause_has_tasks(library: Library, datatable: list[list[str]]) -> None:
    tasks = _pause_of(library).get("tasks")
    assert isinstance(tasks, list), repr(tasks)
    header, *rows = datatable
    assert len(tasks) == len(rows), tasks
    for task, row in zip(tasks, rows, strict=True):
        _assert_task_cells(task, dict(zip(header, row, strict=True)))


@then(parsers.re(r"^the pause of the library result has id (?P<pause_id>\d+)$"))
def _pause_has_id(library: Library, pause_id: str) -> None:
    assert _pause_of(library).get("id") == int(pause_id)


@then(
    parsers.re(
        r'^the pause of the library result is the one in the run file of "(?P<run_id>[^"]+)"$'
    )
)
def _pause_is_the_run_files(library: Library, run_id: str) -> None:
    held = _run_file(library, run_id).get("pause")
    assert isinstance(held, dict), repr(held)
    assert _pause_of(library) == held


@then(parsers.re(r'^the trace of "(?P<run_id>[^"]+)" has these entries, in order:$'))
def _trace_has_entries(library: Library, run_id: str, datatable: list[list[str]]) -> None:
    trace = _run_file(library, run_id).get("trace")
    assert isinstance(trace, list), repr(trace)
    _header, *rows = datatable
    actual = [
        (entry.get("step"), _passes_text(entry.get("passes", [])))
        for entry in trace
        if isinstance(entry, dict)
    ]
    assert actual == [(row[0], row[1]) for row in rows]


@then("the library raises AnswersRefusedError with these problems:")
def _raises_refused_with_problems(library: Library, datatable: list[list[str]]) -> None:
    error = _raised(library, "AnswersRefusedError")
    assert isinstance(error, api.AnswersRefusedError)
    header, *rows = datatable
    expected: list[tuple[int, str | None, str, str]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        expected.append((int(cells["task"]), cells["key"] or None, cells["gate"], cells["message"]))
    actual = [(each.task, each.key, each.gate, each.message) for each in error.problems]
    assert actual == expected


@then(
    parsers.re(
        r'^the pause in the run file of "(?P<run_id>[^"]+)" has "(?P<key>[^"]+)" '
        r'with "(?P<value>[^"]+)"$'
    )
)
def _pause_in_run_file_has(library: Library, run_id: str, key: str, value: str) -> None:
    pause = _run_file(library, run_id).get("pause")
    assert isinstance(pause, dict), repr(pause)
    assert pause.get(key) == value, pause


def _entry_of_step(library: Library, run_id: str, step: str) -> dict[str, object]:
    trace = _run_file(library, run_id).get("trace")
    assert isinstance(trace, list), repr(trace)
    found = [entry for entry in trace if isinstance(entry, dict) and entry.get("step") == step]
    assert found, f"the run file of {run_id} has no entry for step {step}"
    return found[0]


@then(
    parsers.re(
        r'^the trace entry of step "(?P<step>[^"]+)" in "(?P<run_id>[^"]+)" '
        rf'has "(?P<key>[^"]+)" with (?P<value>{_JSON_SCALAR})$'
    )
)
def _entry_has(library: Library, step: str, run_id: str, key: str, value: str) -> None:
    entry = _entry_of_step(library, run_id, step)
    assert key in entry, entry
    assert _same_json(entry[key], json.loads(value)), entry[key]


@then(
    parsers.re(
        r'^the trace entry of step "(?P<step>[^"]+)" in "(?P<run_id>[^"]+)" '
        r'has no "(?P<key>[^"]+)"$'
    )
)
def _entry_lacks(library: Library, step: str, run_id: str, key: str) -> None:
    assert key not in _entry_of_step(library, run_id, step)


# ---------------------------------------------------------------- AIP record through the library

EXPORT_CREATED = datetime(2026, 1, 2, 10, 0, tzinfo=UTC)
EXPORT_FINISHED = datetime(2026, 1, 2, 10, 5, tzinfo=UTC)


@dataclass
class Exported:
    """What the last export came to: the folder as it was loaded, and the record it gave."""

    loaded: api.LoadedProcedure | None = None
    record: api.JsonObject | None = None


@pytest.fixture
def exported() -> Exported:
    return Exported()


@when(parsers.re(r'^I export the run "(?P<run_id>[^"]+)" through the library$'))
def _export_plain(library: Library, exported: Exported, run_id: str) -> None:
    _export(library, exported, run_id, EXPORT_CREATED, EXPORT_FINISHED)


@when(
    parsers.re(
        r'^I export the run "(?P<run_id>[^"]+)" through the library, '
        r'created at "(?P<created>[^"]+)" and finished at "(?P<finished>[^"]+)"$'
    )
)
def _export_at(
    library: Library, exported: Exported, run_id: str, created: str, finished: str
) -> None:
    _export(
        library,
        exported,
        run_id,
        datetime.fromisoformat(created),
        datetime.fromisoformat(finished),
    )


def _only_procedure_folder(root: Path) -> Path:
    folders = sorted(path for path in root.iterdir() if (path / "procedure.aip").is_file())
    assert len(folders) == 1, f"expected one procedure folder, found {folders!r}"
    return folders[0]


def _export(
    library: Library, exported: Exported, run_id: str, created: datetime, finished: datetime
) -> None:
    library.result = None
    library.error = None
    run_file = _run_file(library, run_id)
    folder = _only_procedure_folder(library.root)
    with _error_kept(library):
        exported.loaded = api.load(folder)
        exported.record = api.aip_record(
            exported.loaded, run_file, workdir="/work", created=created, finished=finished
        )


def _record_of(library: Library, exported: Exported) -> api.JsonObject:
    assert library.error is None, f"the export raised {library.error!r}"
    assert exported.record is not None, "the export gave no record"
    return exported.record


def _record_value_at(record: api.JsonObject, path: str) -> object:
    value: object = record
    for key in path.split("."):
        assert isinstance(value, dict), f"no value at {path!r} in {record!r}"
        assert key in value, f"no value at {path!r} in {record!r}"
        value = value[key]
    return value


@then(parsers.re(rf'^the AIP record has "(?P<path>[^"]+)" with (?P<value>{_JSON_SCALAR})$'))
def _record_has(library: Library, exported: Exported, path: str, value: str) -> None:
    held = _record_value_at(_record_of(library, exported), path)
    assert _same_json(held, json.loads(value)), held


@then("the AIP record has the bundle id of the loaded procedure")
def _record_has_bundle_id(library: Library, exported: Exported) -> None:
    record = _record_of(library, exported)
    assert exported.loaded is not None, "no procedure was loaded"
    assert exported.loaded.bundle_id
    assert record.get("bundle_id") == exported.loaded.bundle_id


@then(parsers.re(r'^the history of the AIP record has the steps "(?P<steps>[^"]+)"$'))
def _record_history_steps(library: Library, exported: Exported, steps: str) -> None:
    history = _record_value_at(_record_of(library, exported), "run.history")
    assert isinstance(history, list), history
    names = [entry.get("step") for entry in history if isinstance(entry, dict)]
    assert names == steps.split(", ")


# ---------------------------------------------------------------- Then: what the observer saw


def _observed(library: Library) -> list[Observed]:
    _clean(library)
    with library.lock:
        return list(library.observed)


def _detail_of(event: api.RunEvent) -> str:
    match event:
        case api.StepStarted():
            return event.kind
        case api.AttemptRejected():
            return f"{event.attempt}, {event.gate}"
        case api.AttemptAccepted():
            return str(event.attempt)
        case api.StepFinished() | api.RunFinished():
            return event.status


def _passes_of(event: api.RunEvent) -> str:
    if isinstance(event, api.RunFinished):
        return ""
    return ", ".join(f"{each.loop} {each.number}" for each in event.passes)


@then("the observer got these events, in order:")
def _observer_got(library: Library, datatable: list[list[str]]) -> None:
    _header, *rows = datatable
    expected = [(row[0], row[1], row[2]) for row in rows]
    actual = [
        (_event_name(seen.event), _step_of(seen.event), _detail_of(seen.event))
        for seen in _observed(library)
    ]
    assert actual == expected


@then(parsers.re(r'^at each "(?P<name>[a-z_]+)" event the run file already held that step$'))
def _run_file_held_the_step(library: Library, name: str) -> None:
    seen = [each for each in _observed(library) if _event_name(each.event) == name]
    assert seen, f"the observer got no {name} event"
    assert [each.last_step for each in seen] == [_step_of(each.event) for each in seen]


@then(
    parsers.re(
        r'^at the "(?P<name>[a-z_]+)" event the run file already had status "(?P<status>[a-z]+)"$'
    )
)
def _run_file_had_status(library: Library, name: str, status: str) -> None:
    seen = [each for each in _observed(library) if _event_name(each.event) == name]
    assert seen, f"the observer got no {name} event"
    assert [each.status for each in seen] == [status] * len(seen)


@then(
    parsers.re(
        r'^the "(?P<name>[a-z_]+)" events of step "(?P<step>[^"]+)" had these passes, in order:$'
    )
)
def _events_had_passes(library: Library, name: str, step: str, datatable: list[list[str]]) -> None:
    _header, *rows = datatable
    seen = [
        each.event
        for each in _observed(library)
        if (_event_name(each.event), _step_of(each.event)) == (name, step)
    ]
    assert [_passes_of(event) for event in seen] == [row[0] for row in rows]


@then(parsers.re(r'^the observer got no event of step "(?P<step>[^"]+)"$'))
def _observer_got_none_of_step(library: Library, step: str) -> None:
    seen = _observed(library)
    assert seen, "the observer got no event at all"
    assert [each for each in seen if _step_of(each.event) == step] == []


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" '
        r'in the run file of "(?P<run_id>[^"]+)" '
        r'has "(?P<key>[^"]+)" with (?P<value>' + _JSON_SCALAR + r")$"
    )
)
def _attempt_has(
    library: Library, number: str, step: str, run_id: str, key: str, value: str
) -> None:
    _clean(library)
    attempt = _attempt_of(_run_file(library, run_id), step, int(number))
    assert key in attempt, attempt
    assert _same_json(attempt[key], json.loads(value)), attempt


# ---------------------------------------------------------------- Then: the loaded procedure


def _loaded(library: Library) -> api.LoadedProcedure:
    _clean(library)
    assert library.loaded is not None, "nothing was loaded"
    return library.loaded


@then(
    parsers.re(
        r'^the loaded procedure is named "(?P<name>[^"]+)" and has a bundle id and no config id$'
    )
)
def _loaded_identity(library: Library, name: str) -> None:
    loaded = _loaded(library)
    assert loaded.name == name
    assert loaded.bundle_id
    assert loaded.config_id is None


@then("the loaded procedure has these diagnostics:")
def _loaded_diagnostics(library: Library, datatable: list[list[str]]) -> None:
    loaded = _loaded(library)
    assert _described(loaded.warnings) == _expected_diagnostics(datatable)


@then("the loaded procedure declares these inputs, in order:")
def _loaded_inputs(library: Library, datatable: list[list[str]]) -> None:
    loaded = _loaded(library)
    header, *rows = datatable
    expected: list[tuple[object, ...]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        labels = tuple(cells["labels"].split(", ")) if cells["labels"] else ()
        expected.append((cells["name"], cells["type"], labels, cells["description"]))
    declared = loaded.inputs
    assert isinstance(declared, tuple | list), repr(declared)
    actual = [
        tuple(getattr(item, name, None) for name in ("name", "type", "labels", "description"))
        for item in declared
    ]
    assert actual == expected


# ---------------------------------------------------------------- Then: what each attempt used


def _attempt_of(record: object, step: str, number: int) -> dict[str, object]:
    """The attempt `number` (from 1) of the first trace entry of the step."""
    trace = record.get("trace") if isinstance(record, dict) else None
    entries = (
        [entry for entry in trace if isinstance(entry, dict) and entry.get("step") == step]
        if isinstance(trace, list)
        else []
    )
    assert entries, f"the run file has no entry for step {step}: {record!r}"
    log = entries[0].get("log")
    assert isinstance(log, list), f"the entry of step {step} has no log: {entries[0]!r}"
    assert 0 < number <= len(log), f"step {step} has no attempt {number}: {log!r}"
    attempt = log[number - 1]
    assert isinstance(attempt, dict), repr(attempt)
    return attempt


def _written_run_file(world: World) -> object:
    assert world.run_id(), "no run file was written"
    return json.loads(world.run_file_path().read_text(encoding="utf-8"))


def _assert_used(attempt: dict[str, object], key: str, tokens: int, cost: float | None) -> None:
    usage = attempt.get(key)
    assert isinstance(usage, dict), f"the attempt has no {key}: {attempt!r}"
    assert usage.get("input_tokens") == tokens, usage
    assert "cost_usd" in usage, usage
    assert usage["cost_usd"] == cost, usage


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" '
        r'in the run file of "(?P<run_id>[^"]+)" '
        r"used (?P<tokens>\d+) input tokens and (?P<cost>\d+\.\d+) USD$"
    )
)
def _attempt_used(
    library: Library, number: str, step: str, run_id: str, tokens: str, cost: str
) -> None:
    attempt = _attempt_of(_run_file(library, run_id), step, int(number))
    _assert_used(attempt, "usage", int(tokens), float(cost))


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" '
        r'in the run file of "(?P<run_id>[^"]+)" '
        r'has no "(?P<key>[^"]+)"$'
    )
)
def _attempt_has_no(library: Library, number: str, step: str, run_id: str, key: str) -> None:
    attempt = _attempt_of(_run_file(library, run_id), step, int(number))
    assert key not in attempt, attempt


@then(
    parsers.re(
        r'^the judge of attempt (?P<number>\d+) of step "(?P<step>[^"]+)" in the run file of '
        r'"(?P<run_id>[^"]+)" used (?P<tokens>\d+) input tokens and an unknown cost$'
    )
)
def _judge_used(library: Library, number: str, step: str, run_id: str, tokens: str) -> None:
    attempt = _attempt_of(_run_file(library, run_id), step, int(number))
    _assert_used(attempt, "judge_usage", int(tokens), None)


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" in the run file of that run '
        r'has "(?P<key>[^"]+)":$'
    )
)
def _run_attempt_has(world: World, number: str, step: str, key: str, docstring: str) -> None:
    attempt = _attempt_of(_written_run_file(world), step, int(number))
    assert key in attempt, attempt
    assert attempt[key] == json.loads(docstring), attempt


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" in the run file of that run '
        r'has "(?P<key>[^"]+)" with (?P<value>' + _JSON_SCALAR + r")$"
    )
)
def _run_attempt_has_scalar(world: World, number: str, step: str, key: str, value: str) -> None:
    attempt = _attempt_of(_written_run_file(world), step, int(number))
    assert key in attempt, attempt
    assert _same_json(attempt[key], json.loads(value)), attempt


@then(
    parsers.re(
        r'^attempt (?P<number>\d+) of step "(?P<step>[^"]+)" in the run file of that run '
        r'has no "(?P<key>[^"]+)"$'
    )
)
def _run_attempt_has_no(world: World, number: str, step: str, key: str) -> None:
    attempt = _attempt_of(_written_run_file(world), step, int(number))
    assert key not in attempt, attempt


# ---------------------------------------------------------------- make through the library


class LibraryMakeAgent:
    """Writes the files of the fixtures of the scenario, in order, repeating the last ones."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        library = self.library
        index = sum(1 for earlier in library.asked if earlier.role == "agent")
        library.asked.append(request)
        library.stop_if_asked(request)
        library.make_events.append(("asked", request.attempt))
        if library.make_unavailable is not None:
            raise api.AgentUnavailableError(library.make_unavailable)
        answers = library.answers.get("make")
        assert answers, "the library agent has no fixtures to make"
        text, usage = answers[min(index, len(answers) - 1)]
        return api.AgentReply(text=text, usage=usage)


class LibraryMakeCheck:
    """Remembers every folder it is shown, and answers as the scenario says."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def problems(self, candidate: api.MakeCandidate) -> list[str]:
        library = self.library
        library.make_checked.append(candidate)
        if library.make_check_kind == "breaks" and library.make_check_error is not None:
            raise library.make_check_error
        if library.make_check_kind == "refuses" and not any(
            path.startswith("scripts/") for path in candidate.files
        ):
            return [library.make_check_text]
        return []


class LibraryMakeCancellation:
    """Asks for the stop once the agent has been asked as many times as the scenario says."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def requested(self) -> bool:
        limit = self.library.make_cancel_after
        asked = sum(1 for request in self.library.asked if request.role == "agent")
        return limit is not None and asked >= limit


class LibraryMakeObserver:
    """Keeps each attempt it is told, and when."""

    def __init__(self, library: Library) -> None:
        self.library = library

    def notify(self, attempt: api.MakeAttempt) -> None:
        self.library.make_told.append(attempt)
        self.library.make_events.append(("told", attempt.number))


def _fixture_file_map(name: str) -> dict[str, str]:
    files: dict[str, str] = json.loads(fixture_files(name))["files"]
    return files


def _make_answer(files: dict[str, str]) -> list[tuple[str, api.Usage | None]]:
    return [(json.dumps({"files": files}), None)]


@given("a library agent that makes these fixtures:")
def _library_makes_fixtures(library: Library, datatable: list[list[str]]) -> None:
    header, *rows = datatable
    answers: list[tuple[str, api.Usage | None]] = []
    for row in rows:
        cells = dict(zip(header, row, strict=True))
        answers.append((fixture_files(cells["fixture"]), _usage_of(cells)))
    library.answers["make"] = answers


@given(
    parsers.re(
        r'^a library agent that makes the fixture "(?P<name>[^"]+)" without "(?P<path>[^"]+)"$'
    )
)
def _library_makes_without(library: Library, name: str, path: str) -> None:
    files = _fixture_file_map(name)
    files.pop(path)
    library.answers["make"] = _make_answer(files)


@given(
    parsers.re(
        r'^a library agent that makes the fixture "(?P<name>[^"]+)" '
        r'with its script as "(?P<path>[^"]+)"$'
    )
)
def _library_makes_script_as(library: Library, name: str, path: str) -> None:
    files = _fixture_file_map(name)
    script = next(each for each in files if each != "procedure.aip")
    files[path] = files.pop(script)
    library.answers["make"] = _make_answer(files)


@given(
    parsers.re(
        r'^a library agent that makes the fixture "(?P<name>[^"]+)" '
        r'with its script also as "(?P<path>[^"]+)"$'
    )
)
def _library_makes_script_also_as(library: Library, name: str, path: str) -> None:
    files = _fixture_file_map(name)
    script = next(each for each in files if each != "procedure.aip")
    files[path] = files[script] + "\n# the same file, written again\n"
    library.answers["make"] = _make_answer(files)


@given(
    parsers.re(r'^a library agent that cannot answer a make because "(?P<cause>[^"]+)"$'),
)
def _library_cannot_make(library: Library, cause: str) -> None:
    library.make_unavailable = cause


@given(
    parsers.re(r'^a library check that refuses a folder with no script, saying "(?P<text>[^"]+)"$')
)
def _library_check_refuses(library: Library, text: str) -> None:
    library.make_check_kind = "refuses"
    library.make_check_text = text


@given("a library check that accepts every folder")
def _library_check_accepts(library: Library) -> None:
    library.make_check_kind = "accepts"


@given(parsers.re(r'^a library check that breaks with "(?P<text>[^"]+)"$'))
def _library_check_breaks(library: Library, text: str) -> None:
    library.make_check_kind = "breaks"
    library.make_check_error = RuntimeError(text)


@given(
    parsers.re(r'^the caller gives the file "(?P<path>[^"]+)" of the fixture "(?P<name>[^"]+)"$')
)
def _caller_gives_file(library: Library, path: str, name: str) -> None:
    library.make_given[path] = _fixture_file_map(name)[path]


@given(parsers.re(r'^the agent may write only in "(?P<names>[^"]+)"$'))
def _agent_may_write_only(library: Library, names: str) -> None:
    library.make_writable = frozenset(name.strip() for name in names.split(","))


@given(
    parsers.re(r"^the make is cancelled once the agent has been asked (?P<count>\d+) times?$"),
    converters={"count": int},
)
def _make_cancelled_after(library: Library, count: int) -> None:
    library.make_cancel_after = count


def _make(
    library: Library,
    monkeypatch: pytest.MonkeyPatch,
    description: str,
    *,
    max_attempts: int = 5,
    make_id: str = "make",
    context: tuple[api.MakeContext, ...] = (),
    given: dict[str, str] | None = None,
    writable: frozenset[str] | None = None,
    decisions: bool = True,
) -> None:
    library.make_result = None
    library.error = None
    monkeypatch.chdir(library.root)
    chosen_writable = library.make_writable if writable is None else writable
    ports = api.MakePorts(
        agent=LibraryMakeAgent(library),
        check=LibraryMakeCheck(library) if library.make_check_kind is not None else None,
        cancellation=(
            LibraryMakeCancellation(library) if library.make_cancel_after is not None else None
        ),
        observer=LibraryMakeObserver(library),
    )
    options = api.MakeOptions(
        context=context,
        given=library.make_given if given is None else given,
        writable=api.MakeOptions().writable if chosen_writable is None else chosen_writable,
        decisions=decisions,
        max_attempts=max_attempts,
        make_id=make_id,
    )
    with _error_kept(library):
        library.make_result = api.make(description, ports, options)


@when(parsers.re(r'^I make "(?P<description>[^"]+)" through the library$'))
def _make_plain(library: Library, monkeypatch: pytest.MonkeyPatch, description: str) -> None:
    _make(library, monkeypatch, description)


@when(parsers.re(r'^I make "(?P<description>[^"]+)" through the library without decisions$'))
def _make_without_decisions(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str
) -> None:
    _make(library, monkeypatch, description, decisions=False)


@when(parsers.re(r'^I make "(?P<description>[^"]+)" through the library as "(?P<make_id>[^"]+)"$'))
def _make_as(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, make_id: str
) -> None:
    _make(library, monkeypatch, description, make_id=make_id)


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library '
        r"with at most (?P<count>\d+) attempts?$"
    ),
    converters={"count": int},
)
def _make_at_most(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, count: int
) -> None:
    _make(library, monkeypatch, description, max_attempts=count)


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library '
        r'with max_attempts "(?P<count>-?\d+)"$'
    ),
    converters={"count": int},
)
def _make_with_max_attempts(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, count: int
) -> None:
    _make(library, monkeypatch, description, max_attempts=count)


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library with given "(?P<path>[^"]+)"$'
    )
)
def _make_with_given(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, path: str
) -> None:
    paths = [each.strip() for each in path.split(",")]
    given = {each: "given text" if len(paths) == 1 else f"text of {each}" for each in paths}
    _make(library, monkeypatch, description, given=given)


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library with writable "(?P<name>[^"]+)"$'
    )
)
def _make_with_writable(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, name: str
) -> None:
    _make(library, monkeypatch, description, writable=frozenset({name}))


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library '
        r'with make_id "(?P<make_id>[^"]+)"$'
    )
)
def _make_with_make_id(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, make_id: str
) -> None:
    _make(library, monkeypatch, description, make_id=make_id)


@when(
    parsers.re(
        r'^I make "(?P<description>[^"]+)" through the library '
        r'with the context file "(?P<name>[^"]+)"$'
    )
)
def _make_with_context(
    library: Library, monkeypatch: pytest.MonkeyPatch, description: str, name: str
) -> None:
    text = (library.root / name).read_text(encoding="utf-8")
    _make(library, monkeypatch, description, context=(api.MakeContext(name=name, text=text),))


# ---------------------------------------------------------------- Then: the make result


def _made(library: Library) -> api.MakeResult:
    _clean(library)
    assert library.make_result is not None, "the make returned no result"
    return library.make_result


def _make_attempt(library: Library, number: str) -> api.MakeAttempt:
    found = [each for each in _made(library).attempts if each.number == int(number)]
    assert found, f"the make has no attempt {number}"
    return found[0]


def _make_prompt(library: Library, number: str) -> str:
    _clean(library)
    found = [r for r in _asked(library) if r.role == "agent" and r.attempt == int(number)]
    assert found, f"the agent was never asked for attempt {number}"
    return found[0].prompt


def _names(text: str) -> list[str]:
    return sorted(part.strip() for part in text.split(","))


@then(
    parsers.re(r'^the make has status "(?P<status>[a-z]+)" after (?P<count>\d+) attempts?$'),
    converters={"count": int},
)
def _make_status(library: Library, status: str, count: int) -> None:
    result = _made(library)
    assert (result.status, len(result.attempts)) == (status, count)


@then(parsers.re(r'^the made files are "(?P<names>[^"]+)"$'))
def _made_files(library: Library, names: str) -> None:
    assert sorted(_made(library).files) == _names(names)


@then("there are no made files")
def _no_made_files(library: Library) -> None:
    assert dict(_made(library).files) == {}


@then(parsers.re(r"^attempt (?P<number>\d+) of the make has no problems$"))
def _make_attempt_has_no_problems(library: Library, number: str) -> None:
    assert _make_attempt(library, number).problems == ()


@then(
    parsers.re(
        r"^attempt (?P<number>\d+) of the make has (?P<count>\d+) problems?, "
        r'containing "(?P<text>[^"]+)"$'
    ),
    converters={"count": int},
)
def _make_attempt_has_problems(library: Library, number: str, count: int, text: str) -> None:
    problems = _make_attempt(library, number).problems
    assert len(problems) == count, problems
    assert any(text in problem for problem in problems), problems


@then(
    parsers.re(
        r"^attempt (?P<number>\d+) of the make used (?P<tokens>\d+) input tokens "
        r"and (?P<cost>\d+(?:\.\d+)?) USD$"
    )
)
def _make_attempt_used(library: Library, number: str, tokens: str, cost: str) -> None:
    usage = _make_attempt(library, number).usage
    assert usage is not None, "the attempt has no usage"
    assert usage.input_tokens == int(tokens)
    assert usage.cost_usd == float(cost)


@then(parsers.re(r"^attempt (?P<number>\d+) of the make has no usage$"))
def _make_attempt_has_no_usage(library: Library, number: str) -> None:
    assert _make_attempt(library, number).usage is None


@then(parsers.re(r"^attempt (?P<number>\d+) of the make was not answered and has no usage$"))
def _make_attempt_not_answered(library: Library, number: str) -> None:
    attempt = _make_attempt(library, number)
    assert attempt.answered is False
    assert attempt.usage is None


@then(parsers.re(r'^the prompt of make attempt (?P<number>\d+) contains "(?P<text>[^"]+)"$'))
def _make_prompt_contains(library: Library, number: str, text: str) -> None:
    assert text in _make_prompt(library, number)


@then(
    parsers.re(r'^the prompt of make attempt (?P<number>\d+) does not contain "(?P<text>[^"]+)"$')
)
def _make_prompt_does_not_contain(library: Library, number: str, text: str) -> None:
    assert text not in _make_prompt(library, number)


@then(
    parsers.re(
        r'^the requests of the make were attempts "(?P<numbers>[^"]+)" of step "(?P<step>[^"]+)", '
        r'role "(?P<role>[^"]+)" and run id "(?P<run_id>[^"]+)"$'
    )
)
def _make_requests(library: Library, numbers: str, step: str, role: str, run_id: str) -> None:
    _clean(library)
    requests = _asked(library)
    assert [request.attempt for request in requests] == [int(n) for n in numbers.split(",")]
    assert {(request.step, request.role, request.run_id) for request in requests} == {
        (step, role, run_id)
    }


def _checked_folders(library: Library, count: int) -> list[api.MakeCandidate]:
    _clean(library)
    assert len(library.make_checked) == count, f"the check saw {len(library.make_checked)} folders"
    return list(library.make_checked)


@then(
    parsers.re(r"^the library check saw (?P<count>\d+) folders?$"),
    converters={"count": int},
)
def _check_saw(library: Library, count: int) -> None:
    _checked_folders(library, count)


@then(
    parsers.re(
        r"^the library check saw (?P<count>\d+) folders?, "
        r'the last with the graph nodes "(?P<nodes>[^"]+)"$'
    ),
    converters={"count": int},
)
def _check_saw_nodes(library: Library, count: int, nodes: str) -> None:
    folders = _checked_folders(library, count)
    assert folders, "the check saw no folder"
    listed = folders[-1].graph.get("nodes")
    assert isinstance(listed, list), listed
    ids = [node.get("id") for node in listed if isinstance(node, dict)]
    assert ids == [part.strip() for part in nodes.split(",")]


@then(
    parsers.re(
        r'^the library check saw (?P<count>\d+) folders?, with the files "(?P<names>[^"]+)"$'
    ),
    converters={"count": int},
)
def _check_saw_files(library: Library, count: int, names: str) -> None:
    folders = _checked_folders(library, count)
    assert [sorted(folder.files) for folder in folders] == [_names(names)] * count


@then(
    parsers.re(
        r'^the make observer was told attempts "(?P<numbers>[^"]+)", the same as in the result$'
    )
)
def _observer_told(library: Library, numbers: str) -> None:
    result = _made(library)
    assert [attempt.number for attempt in library.make_told] == [int(n) for n in numbers.split(",")]
    assert tuple(library.make_told) == result.attempts


@then(
    parsers.re(
        r"^the make observer was told (?P<count>\d+) attempts?, which used "
        r"(?P<tokens>\d+) input tokens and (?P<cost>\d+(?:\.\d+)?) USD$"
    ),
    converters={"count": int},
)
def _observer_told_with_usage(library: Library, count: int, tokens: str, cost: str) -> None:
    told = library.make_told
    assert len(told) == count, told
    usage = told[-1].usage
    assert usage is not None, "the attempt told has no usage"
    assert usage.input_tokens == int(tokens)
    assert usage.cost_usd == float(cost)


@then(parsers.re(r'^the make observer was told the problem "(?P<text>[^"]+)"$'))
def _observer_told_problem(library: Library, text: str) -> None:
    assert library.make_told, "the make observer was told nothing"
    assert list(library.make_told[-1].problems) == [text]


@then(
    parsers.re(
        r"^the make observer was told attempt (?P<told>\d+) "
        r"before the agent was asked for attempt (?P<asked>\d+)$"
    ),
    converters={"told": int, "asked": int},
)
def _observer_told_before_asked(library: Library, told: int, asked: int) -> None:
    _clean(library)
    events = library.make_events
    assert ("told", told) in events, events
    assert ("asked", asked) in events, events
    assert events.index(("told", told)) < events.index(("asked", asked)), events


@then("the working folder is empty")
def _working_folder_is_empty(library: Library) -> None:
    assert list(library.root.iterdir()) == []


@then(parsers.re(r'^the library raises that same error, "(?P<text>[^"]+)"$'))
def _raises_same_error(library: Library, text: str) -> None:
    assert library.error is not None, f"nothing was raised, the result is {library.make_result!r}"
    assert library.error is library.make_check_error
    assert str(library.error) == text


@then(
    parsers.re(
        r"^the prompt of make attempt (?P<number>\d+) is the prompt "
        r'the test agent received for step "(?P<step>[^"]+)"$'
    )
)
def _make_prompt_is_the_cli_prompt(world: World, library: Library, number: str, step: str) -> None:
    prompts = world.agent.prompts(step)
    assert prompts, f"the test agent never received a prompt for step {step}"
    assert _make_prompt(library, number) == prompts[0]


@then(
    parsers.re(
        r"^the prompt of make attempt (?P<number>\d+) is this, "
        r"with the language reference in its place:$"
    )
)
def _make_prompt_is(library: Library, number: str, docstring: str) -> None:
    expected = docstring.replace("<the language reference>", LANGUAGE_REFERENCE)
    assert _make_prompt(library, number).rstrip("\n") == expected.rstrip("\n")
