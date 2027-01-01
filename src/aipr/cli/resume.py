"""aipr resume: run again the step a run failed at, and go on from there."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli.options import Command, add_agent_options
from aipr.cli.report import report_run
from aipr.cli.wiring import run_options, run_ports


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("run_id")
    add_agent_options(parser, agent_required=True)


def _execute(args: argparse.Namespace) -> int:
    loaded = api.load(args.folder)
    store = FileRunStore(args.runs_dir)
    run_file = store.load(args.run_id)
    options = run_options(args, record_times=False, run_id=args.run_id)
    result = api.resume(loaded, run_file, run_ports(args, store), options)
    return report_run(result)


COMMAND = Command("resume a failed or cancelled run", _configure, _execute)
