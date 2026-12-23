"""aipr resume: run again the step a run failed at, and go on from there."""

import argparse
from pathlib import Path

from aipr.cli.options import DEFAULT_MAX_ATTEMPTS, Command, at_least_one, command_line


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--agent-cmd", type=command_line, required=True)
    parser.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    parser.add_argument(
        "--max-attempts", type=at_least_one("--max-attempts"), default=DEFAULT_MAX_ATTEMPTS
    )


def _execute(args: argparse.Namespace) -> int:
    raise NotImplementedError


COMMAND = Command("resume a failed or cancelled run", _configure, _execute)
