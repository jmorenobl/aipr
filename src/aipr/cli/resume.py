"""aipr resume: run again the step a run failed at, or go on with the answers to its pause."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli.exits import EXIT_USAGE
from aipr.cli.options import Command, add_agent_options, at_least_one
from aipr.cli.report import report_run
from aipr.cli.wiring import run_options, run_ports
from aipr.errors import AgentUnavailableError, UsageError
from aipr.jsonio import parse_object


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("run_id")
    parser.add_argument("--pause", type=at_least_one("--pause"))
    parser.add_argument("--answers")
    parser.add_argument("--answered-by")
    add_agent_options(parser)


def _answers_of(args: argparse.Namespace) -> api.PauseAnswers | None:
    """The answers to a pause the command line gives; none when it gives neither option."""
    if args.pause is None and args.answers is None:
        return None
    if args.pause is None or args.answers is None:
        raise UsageError("--answers and --pause go together")
    answers = parse_object(args.answers)
    if answers is None:
        raise UsageError("--answers must be a JSON object")
    return api.PauseAnswers(args.pause, answers, args.answered_by)


def _execute(args: argparse.Namespace) -> int:
    answers = _answers_of(args)
    if answers is None and args.agent_cmd is None:
        raise UsageError("resume needs --agent-cmd, unless it gives the --answers to a --pause")
    loaded = api.load(args.folder)
    store = FileRunStore(args.runs_dir)
    run_file = store.load(args.run_id)
    options = run_options(args, record_times=False, run_id=args.run_id)
    try:
        result = api.resume(loaded, run_file, run_ports(args, store), options, answers)
    except AgentUnavailableError as error:  # the judge of the answers did not run: the pause stands
        print(error)
        return EXIT_USAGE
    return report_run(result)


COMMAND = Command(
    "resume a failed or cancelled run, or answer the pause of a paused one", _configure, _execute
)
