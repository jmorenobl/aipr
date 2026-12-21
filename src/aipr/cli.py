"""Command line entry point of aipr: the composition root, it parses, wires and prints."""

import argparse
import json
import re
import shlex
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path, PurePosixPath
from typing import NoReturn

from aipr.adapters import clock
from aipr.adapters.aiphome import AipHomeStore, read_bundle, read_config_bytes
from aipr.adapters.counting import CallLog, CountingAgent, CountingDecisions
from aipr.adapters.http import UrllibDecisionClient
from aipr.adapters.processes import SubprocessAgent, SubprocessScripts
from aipr.adapters.store import FileRunStore
from aipr.adapters.workspace import (
    copy_procedure,
    relative_files,
    require_free_folder,
    validate_in_temp_dir,
    write_files,
)
from aipr.bench import ArmExecutor, ArmRun, Check, check_reason, run_bench
from aipr.decide import DecideExecutor
from aipr.errors import (
    AgentUnavailableError,
    AiprError,
    MakeFailedError,
    ProcedureError,
    RunFailedError,
    UsageError,
)
from aipr.executors import (
    AgentExecutor,
    Executor,
    ScriptExecutor,
    build_registry,
    refuse_missing_inputs,
)
from aipr.graph import render_mermaid_graph, render_text_graph
from aipr.jsonio import parse_object
from aipr.loader import load_folder
from aipr.make import make_procedure
from aipr.model import Config, JsonObject, JsonValue, Procedure
from aipr.ports import AgentPort, DecisionPort
from aipr.record import RecordMeta, build_record, format_instant
from aipr.runner import Clocks, RunIdentity, RunResult, run_procedure
from aipr.skill import build_skill_prompt, read_skill_answer
from aipr.text import decode_text, not_text_reason
from aipr.trace import format_entry, trace_entries, version_fields, version_lines
from aipr.validation.warnings import procedure_warnings
from aipr.version import RunVersion, run_version

EXIT_OK = 0
EXIT_INVALID_PROCEDURE = 1
EXIT_RUN_FAILED = 2
EXIT_USAGE = 3
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_REPEAT = 5
DEFAULT_MAKE_ATTEMPTS = 5


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def _command(text: str) -> str:
    if not text.strip():
        raise argparse.ArgumentTypeError("the agent command must not be empty")
    try:
        shlex.split(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"--agent-cmd is not a valid command: {error}") from None
    return text


def _at_least_one(option: str) -> Callable[[str], int]:
    """An argparse type for a whole number of at least 1, named `option` in its message."""

    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid int value: {text!r}") from None
        if value < 1:
            raise argparse.ArgumentTypeError(f"{option} must be at least 1")
        return value

    return parse


def _add_run_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("folder", type=Path)
    command.add_argument("--inputs", default="{}")
    command.add_argument("--agent-cmd", type=_command, required=True)
    command.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    command.add_argument(
        "--max-attempts", type=_at_least_one("--max-attempts"), default=DEFAULT_MAX_ATTEMPTS
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="aipr")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run a procedure folder")
    _add_run_options(run)
    run.add_argument("--aip-home", type=Path)
    validate = commands.add_parser("validate", help="validate a procedure folder")
    validate.add_argument("folder", type=Path)
    validate.add_argument("--json", action="store_true")
    graph = commands.add_parser("graph", help="print the flow graph of a procedure folder")
    graph.add_argument("folder", type=Path)
    graph.add_argument("--format", choices=["text", "mermaid"], default="text")
    make = commands.add_parser("make", help="have an agent write a procedure folder")
    make.add_argument("description")
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--agent-cmd", type=_command, required=True)
    make.add_argument("--context", type=Path, action="append", default=[])
    make.add_argument(
        "--max-attempts", type=_at_least_one("--max-attempts"), default=DEFAULT_MAKE_ATTEMPTS
    )
    trace = commands.add_parser("trace", help="print the steps a run executed")
    trace.add_argument("run_id")
    trace.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    trace.add_argument("--step")
    trace.add_argument("--json", action="store_true")
    bench = commands.add_parser("bench", help="compare aipr with a plain skill run")
    _add_run_options(bench)
    bench.add_argument("--skill-cmd", type=_command)
    bench.add_argument("--repeat", type=_at_least_one("--repeat"), default=DEFAULT_REPEAT)
    bench.add_argument("--check")
    bench.add_argument("--json", action="store_true")
    return parser


def _trace(args: argparse.Namespace) -> int:
    record = FileRunStore(args.runs_dir).load(args.run_id)
    entries = trace_entries(record, args.step)
    if args.json:
        report: JsonObject = {
            "run_id": args.run_id,
            **version_fields(record),
            "status": record.get("status"),
            "result": record.get("result"),
            "state": record.get("state"),
            "trace": list[JsonValue](entries),
        }
        if "failure" in record:
            report["failure"] = record["failure"]
        print(json.dumps(report))
    else:
        for line in version_lines(record):
            print(line)
        for entry in entries:
            print(format_entry(entry, detailed=args.step is not None))
    return EXIT_OK


def _graph(args: argparse.Namespace) -> int:
    procedure, _config = load_folder(args.folder)
    if args.format == "mermaid":
        print(render_mermaid_graph(procedure))
    else:
        print(render_text_graph(procedure))
    return EXIT_OK


def _diagnostic(error: ProcedureError) -> JsonObject:
    """Split a message shaped "<severity> <code>: <text>" into its parts."""
    found = re.search(r"\b(error|warning|info) (\w+): ", str(error))
    if found is None:
        return {"severity": "error", "code": "invalid", "message": str(error)}
    return {
        "severity": found.group(1),
        "code": found.group(2),
        "message": str(error)[found.end() :],
    }


def _validate(args: argparse.Namespace) -> int:
    try:
        procedure, _config = load_folder(args.folder)
    except ProcedureError as error:
        if not args.json:
            raise
        report: JsonObject = {"ok": False, "diagnostics": [_diagnostic(error)]}
        print(json.dumps(report))
        return EXIT_INVALID_PROCEDURE
    warnings = procedure_warnings(procedure)
    if args.json:
        diagnostics = [_diagnostic(ProcedureError(text)) for text in warnings]
        print(json.dumps({"ok": True, "diagnostics": diagnostics}))
    else:
        for text in warnings:
            print(text)
        print(f"ok {procedure.name}: {len(procedure.steps)} steps")
    return EXIT_OK


def _make(args: argparse.Namespace) -> int:
    out: Path = args.out
    require_free_folder(out)
    context = [_read_context(path) for path in args.context]
    result = make_procedure(
        args.description,
        context,
        SubprocessAgent(args.agent_cmd),
        validate_in_temp_dir,
        args.max_attempts,
    )
    try:
        write_files(out, result.files)
    except OSError as error:
        raise MakeFailedError(f"cannot write {out}: {error}") from error
    for line in result.log:
        print(line)
    for relative in result.files:
        print(f"wrote {out / relative}")
    return EXIT_OK


def _read_context(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise UsageError(f"cannot read context file {path}") from error
    try:
        text = decode_text(data)
    except UnicodeDecodeError as error:
        reason = not_text_reason(data, error)
        raise UsageError(f"cannot read context file {path}: {reason}") from error
    return f"Context {path}:\n{text}"


def _program_name(command: str) -> str:
    """The base name of the program an agent command starts, or "" if it cannot be split."""
    try:
        words = shlex.split(command)
    except ValueError:
        return ""
    return PurePosixPath(words[0]).name if words else ""


def _registry(
    args: argparse.Namespace,
    config: Config,
    agent_for: Callable[[str], AgentPort],
    decisions: DecisionPort,
    requires: tuple[tuple[str, str], ...],
) -> Mapping[str, Executor]:
    agent = AgentExecutor(
        agent_for(args.agent_cmd),
        SubprocessScripts(args.folder),
        config,
        args.max_attempts,
        agent_for,
        _program_name(args.agent_cmd),
        _monotonic,
        lambda path: (args.folder / path).as_posix(),
    )
    return build_registry(
        agent,
        ScriptExecutor(agent.scripts, requires),
        DecideExecutor(decisions, config.decision_model, _monotonic),
    )


def _monotonic() -> float:
    """Read the clock through its module at call time, so a test can replace it."""
    return clock.monotonic()


def _inputs(args: argparse.Namespace) -> JsonObject:
    inputs = parse_object(args.inputs)
    if inputs is None:
        raise UsageError("--inputs must be a JSON object")
    return inputs


def _new_run_id() -> str:
    return uuid.uuid4().hex[:12]


def _prepared_store(args: argparse.Namespace) -> FileRunStore:
    store = FileRunStore(args.runs_dir)
    store.prepare()
    return store


def _read_version(folder: Path) -> RunVersion:
    """Read the folder once and name the version of a run: its bundle and its aipr.toml."""
    source, files = read_bundle(folder)
    return run_version(source, files, read_config_bytes(folder))


def _run(args: argparse.Namespace) -> RunResult:
    inputs = _inputs(args)
    procedure, config = load_folder(args.folder)
    version = _read_version(args.folder)
    registry = _registry(args, config, SubprocessAgent, UrllibDecisionClient(), procedure.requires)
    store = _prepared_store(args)
    run_id = _new_run_id()
    identity = RunIdentity(run_id, version)
    if args.aip_home is None:
        clocks = Clocks(None, _monotonic)
        return run_procedure(procedure, inputs, registry, store, identity, clocks)
    home = AipHomeStore(args.aip_home)
    home.prepare()
    created = clock.now()
    clocks = Clocks(lambda: format_instant(clock.now()), _monotonic)
    result = run_procedure(procedure, inputs, registry, store, identity, clocks)
    meta = RecordMeta(
        version.bundle_id,
        str(args.folder.resolve()),
        str(Path.cwd().resolve()),
        created,
        clock.now(),
    )
    home.save(run_id, build_record(store.load(run_id), procedure, meta))
    return result


def _aipr_arm(
    args: argparse.Namespace,
    procedure: Procedure,
    config: Config,
    inputs: JsonObject,
    version: RunVersion,
) -> ArmExecutor:
    store = _prepared_store(args)
    has_decide = any(step.kind == "decide" for step in procedure.steps)

    def execute() -> ArmRun:
        log = CallLog()
        registry = _registry(
            args,
            config,
            lambda command: CountingAgent(SubprocessAgent(command), log),
            CountingDecisions(UrllibDecisionClient(), log),
            procedure.requires,
        )
        identity = RunIdentity(_new_run_id(), version)
        run = run_procedure(procedure, inputs, registry, store, identity)
        return ArmRun(
            run.done,
            run.reason,
            run.result,
            tuple(log.outputs),
            run_id=run.run_id,
            decisions=log.decisions if has_decide else None,
        )

    return execute


def _skill_arm(args: argparse.Namespace, procedure: Procedure, inputs: JsonObject) -> ArmExecutor:
    source = (args.folder / "procedure.aip").read_text(encoding="utf-8")
    command = args.skill_cmd or args.agent_cmd

    def execute() -> ArmRun:
        log = CallLog()
        with copy_procedure(args.folder) as copy:
            agent = CountingAgent(SubprocessAgent(command, copy), log)
            prompt = build_skill_prompt(procedure, source, relative_files(copy), inputs)
            try:
                raw = agent.ask(prompt)
            except AgentUnavailableError as error:
                return ArmRun(False, str(error), None, tuple(log.outputs), answer="")
        answer = read_skill_answer(procedure, raw)
        return ArmRun(
            answer.result is not None, answer.reason, answer.result, tuple(log.outputs), answer=raw
        )

    return execute


def _check(path: str | None, inputs: JsonObject) -> Check | None:
    if path is None:
        return None
    if not Path(path).is_file():
        raise UsageError(f"check {path} is not a file")
    scripts = SubprocessScripts(Path())

    def run_check(result: JsonObject) -> str | None:
        return check_reason(scripts.run(path, {"inputs": inputs, "result": result}))

    return run_check


def _bench(args: argparse.Namespace) -> int:
    inputs = _inputs(args)
    procedure, config = load_folder(args.folder)
    refuse_missing_inputs(procedure.steps[0], inputs)
    check = _check(args.check, inputs)
    version = _read_version(args.folder)
    report = run_bench(
        procedure.name,
        args.repeat,
        args.check,
        (
            _aipr_arm(args, procedure, config, inputs, version),
            _skill_arm(args, procedure, inputs),
        ),
        clock.monotonic,
        check,
    )
    print(json.dumps(report.to_json()) if args.json else report.to_text())
    return EXIT_OK


def _report(result: RunResult) -> str:
    report: JsonObject = {"run_id": result.run_id, "done": result.done}
    if result.done:
        report["result"] = result.result
    else:
        report |= {"failed_step": result.failed_step, "reason": result.reason, "code": result.code}
    return json.dumps(report)


def _exit_code(error: AiprError) -> int:
    if isinstance(error, UsageError):
        return EXIT_USAGE
    if isinstance(error, RunFailedError):
        return EXIT_RUN_FAILED
    return EXIT_INVALID_PROCEDURE


def _run_command(args: argparse.Namespace) -> int:
    result = _run(args)
    print(_report(result))
    return EXIT_OK if result.done else EXIT_RUN_FAILED


_COMMANDS: dict[str, Callable[[argparse.Namespace], int]] = {
    "run": _run_command,
    "validate": _validate,
    "graph": _graph,
    "trace": _trace,
    "make": _make,
    "bench": _bench,
}


def main(argv: list[str] | None = None) -> int:
    """Run aipr with the given arguments (without the program name) and return the exit code."""
    try:
        args = _build_parser().parse_args(argv)
        return _COMMANDS[args.command](args)
    except AiprError as error:
        print(error)
        return _exit_code(error)
