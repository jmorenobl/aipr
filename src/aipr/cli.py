"""Command line entry point of aipr: the composition root, it parses, wires and prints."""

import argparse
import json
import re
import shlex
import uuid
from pathlib import Path
from typing import NoReturn

from aipr.adapters.http import UrllibDecisionClient
from aipr.adapters.processes import SubprocessAgent, SubprocessScripts
from aipr.adapters.store import FileRunStore
from aipr.adapters.workspace import validate_in_temp_dir, write_files
from aipr.decide import DecideExecutor
from aipr.errors import AiprError, MakeFailedError, ProcedureError, UsageError
from aipr.executors import build_registry
from aipr.graph import render_mermaid_graph, render_text_graph
from aipr.jsonio import parse_object
from aipr.loader import load_folder
from aipr.make import make_procedure
from aipr.model import JsonObject, JsonValue
from aipr.runner import RunResult, run_procedure
from aipr.trace import format_entry, trace_entries
from aipr.validator import procedure_warnings

EXIT_OK = 0
EXIT_INVALID_PROCEDURE = 1
EXIT_RUN_FAILED = 2
EXIT_USAGE = 3
DEFAULT_MAX_ATTEMPTS = 3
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


def _attempts(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError("--max-attempts must be at least 1")
    return value


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="aipr")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run a procedure folder")
    run.add_argument("folder", type=Path)
    run.add_argument("--inputs", default="{}")
    run.add_argument("--agent-cmd", type=_command, required=True)
    run.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    run.add_argument("--max-attempts", type=_attempts, default=DEFAULT_MAX_ATTEMPTS)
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
    make.add_argument("--max-attempts", type=_attempts, default=DEFAULT_MAKE_ATTEMPTS)
    trace = commands.add_parser("trace", help="print the steps a run executed")
    trace.add_argument("run_id")
    trace.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    trace.add_argument("--step")
    trace.add_argument("--json", action="store_true")
    return parser


def _trace(args: argparse.Namespace) -> int:
    record = FileRunStore(args.runs_dir).load(args.run_id)
    entries = trace_entries(record, args.step)
    if args.json:
        report: JsonObject = {
            "run_id": args.run_id,
            "status": record.get("status"),
            "result": record.get("result"),
            "state": record.get("state"),
            "trace": list[JsonValue](entries),
        }
        print(json.dumps(report))
    else:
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
    found = re.search(r"\b(error|warning) (\w+): ", str(error))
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
    if out.is_file():
        raise UsageError(f"{out} already exists and is not a directory")
    if out.exists() and any(out.iterdir()):
        raise UsageError(f"{out} already exists and is not empty")
    context = [_read_context(path) for path in args.context]
    result = make_procedure(
        args.description,
        context,
        SubprocessAgent(args.agent_cmd),
        validate_in_temp_dir,
        args.max_attempts,
    )
    write_files(out, result.files)
    for line in result.log:
        print(line)
    for relative in result.files:
        print(f"wrote {out / relative}")
    return EXIT_OK


def _read_context(path: Path) -> str:
    try:
        return f"Context {path}:\n{path.read_text(encoding='utf-8')}"
    except OSError as error:
        raise UsageError(f"cannot read context file {path}") from error


def _run(args: argparse.Namespace) -> RunResult:
    inputs = parse_object(args.inputs)
    if inputs is None:
        raise UsageError("--inputs must be a JSON object")
    procedure, config = load_folder(args.folder)
    registry = {
        **build_registry(
            SubprocessAgent(args.agent_cmd),
            SubprocessScripts(args.folder),
            config,
            args.max_attempts,
            SubprocessAgent,
        ),
        "decide": DecideExecutor(UrllibDecisionClient(), config.decision_model),
    }
    store = FileRunStore(args.runs_dir)
    store.prepare()
    return run_procedure(procedure, inputs, registry, store, uuid.uuid4().hex[:12])


def _report(result: RunResult) -> str:
    report: JsonObject = {"run_id": result.run_id, "done": result.done}
    if result.done:
        report["result"] = result.result
    else:
        report |= {"failed_step": result.failed_step, "reason": result.reason}
    return json.dumps(report)


def _exit_code(error: AiprError) -> int:
    if isinstance(error, UsageError):
        return EXIT_USAGE
    if isinstance(error, MakeFailedError):
        return EXIT_RUN_FAILED
    return EXIT_INVALID_PROCEDURE


def main(argv: list[str] | None = None) -> int:
    """Run aipr with the given arguments (without the program name) and return the exit code."""
    try:
        args = _build_parser().parse_args(argv)
        if args.command == "validate":
            return _validate(args)
        if args.command == "graph":
            return _graph(args)
        if args.command == "trace":
            return _trace(args)
        if args.command == "make":
            return _make(args)
        result = _run(args)
    except AiprError as error:
        print(error)
        return _exit_code(error)
    print(_report(result))
    return EXIT_OK if result.done else EXIT_RUN_FAILED
