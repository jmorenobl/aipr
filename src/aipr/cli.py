"""Command line entry point of aipr: the composition root, it parses, wires and prints."""

import argparse
import json
import uuid
from pathlib import Path
from typing import NoReturn

from aipr.adapters.processes import SubprocessAgent, SubprocessScripts
from aipr.adapters.store import FileRunStore
from aipr.errors import AiprError, ProcedureError, UsageError
from aipr.executors import build_registry
from aipr.graph import render_mermaid_graph, render_text_graph
from aipr.jsonio import parse_object
from aipr.model import Config, JsonObject, Procedure
from aipr.parser import parse_config, parse_procedure
from aipr.runner import RunResult, run_procedure
from aipr.validator import validate_config

EXIT_OK = 0
EXIT_INVALID_PROCEDURE = 1
EXIT_RUN_FAILED = 2
EXIT_USAGE = 3
DEFAULT_MAX_ATTEMPTS = 3


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="aipr")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run a procedure folder")
    run.add_argument("folder", type=Path)
    run.add_argument("--inputs", default="{}")
    run.add_argument("--agent-cmd", required=True)
    run.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    run.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    validate = commands.add_parser("validate", help="validate a procedure folder")
    validate.add_argument("folder", type=Path)
    graph = commands.add_parser("graph", help="print the flow graph of a procedure folder")
    graph.add_argument("folder", type=Path)
    graph.add_argument("--format", choices=["text", "mermaid"], default="text")
    return parser


def _graph(args: argparse.Namespace) -> int:
    procedure, _config = _load(args.folder)
    if args.format == "mermaid":
        print(render_mermaid_graph(procedure))
    else:
        print(render_text_graph(procedure))
    return EXIT_OK


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise ProcedureError(f"error missing_file: {path}") from error


def _load(folder: Path) -> tuple[Procedure, Config]:
    procedure = parse_procedure(_read_text(folder / "procedure.aip"))
    toml_path = folder / "aipr.toml"
    config = parse_config(_read_text(toml_path)) if toml_path.is_file() else Config()
    validate_config(procedure, config)
    return procedure, config


def _validate(args: argparse.Namespace) -> int:
    _load(args.folder)
    print("valid")
    return EXIT_OK


def _run(args: argparse.Namespace) -> RunResult:
    inputs = parse_object(args.inputs)
    if inputs is None:
        raise UsageError("--inputs must be a JSON object")
    procedure, config = _load(args.folder)
    registry = build_registry(
        SubprocessAgent(args.agent_cmd),
        SubprocessScripts(args.folder),
        config,
        args.max_attempts,
        SubprocessAgent,
    )
    store = FileRunStore(args.runs_dir)
    return run_procedure(procedure, inputs, registry, store, uuid.uuid4().hex[:12])


def _report(result: RunResult) -> str:
    report: JsonObject = {"run_id": result.run_id, "done": result.done}
    if result.done:
        report["result"] = result.result
    else:
        report |= {"failed_step": result.failed_step, "reason": result.reason}
    return json.dumps(report)


def _exit_code(error: AiprError) -> int:
    return EXIT_USAGE if isinstance(error, UsageError) else EXIT_INVALID_PROCEDURE


def main(argv: list[str] | None = None) -> int:
    """Run aipr with the given arguments (without the program name) and return the exit code."""
    try:
        args = _build_parser().parse_args(argv)
        if args.command == "validate":
            return _validate(args)
        if args.command == "graph":
            return _graph(args)
        result = _run(args)
    except AiprError as error:
        print(error)
        return _exit_code(error)
    print(_report(result))
    return EXIT_OK if result.done else EXIT_RUN_FAILED
