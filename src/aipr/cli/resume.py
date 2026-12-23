"""aipr resume: run again the step a run failed at, and go on from there."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli.options import DEFAULT_MAX_ATTEMPTS, Command, at_least_one, command_line
from aipr.cli.report import run_exit_code, run_report
from aipr.cli.wiring import run_options, run_ports


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--agent-cmd", type=command_line, required=True)
    parser.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    parser.add_argument(
        "--max-attempts", type=at_least_one("--max-attempts"), default=DEFAULT_MAX_ATTEMPTS
    )


def _execute(args: argparse.Namespace) -> int:
    loaded = api.load(args.folder)
    store = FileRunStore(args.runs_dir)
    run_file = store.load(args.run_id)
    ports = run_ports(args, store)
    result = api.resume(loaded, run_file, ports, run_options(args, False, args.run_id))
    print(run_report(result))
    return run_exit_code(result)


COMMAND = Command("resume a failed or cancelled run", _configure, _execute)
