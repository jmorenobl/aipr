"""The adapters and the options of a run, from the arguments of its command."""

import argparse
import shlex
import uuid
from pathlib import PurePosixPath

from aipr import api
from aipr.adapters import (
    FileRunStore,
    SubprocessAgent,
    SubprocessScripts,
    SystemClock,
    UrllibDecisionClient,
)


def _program_name(command: str | None) -> str:
    """The base name of the program an agent command starts, or "" if there is none or it
    cannot be split."""
    if command is None:
        return ""
    try:
        words = shlex.split(command)
    except ValueError:
        return ""
    return PurePosixPath(words[0]).name if words else ""


def run_ports(args: argparse.Namespace, store: FileRunStore) -> api.RunPorts:
    return api.RunPorts(
        agent=None if args.agent_cmd is None else SubprocessAgent(args.agent_cmd),
        scripts=SubprocessScripts(args.folder),
        store=store,
        clock=SystemClock(),
        decisions=UrllibDecisionClient(),
        judge_for=SubprocessAgent,
    )


def run_options(
    args: argparse.Namespace, record_times: bool, run_id: str | None = None
) -> api.RunOptions:
    """The options of a run: a new run id unless it is the run being resumed."""
    return api.RunOptions(
        run_id=uuid.uuid4().hex[:12] if run_id is None else run_id,
        max_attempts=args.max_attempts,
        agent_name=_program_name(args.agent_cmd),
        record_times=record_times,
    )


def prepared_store(args: argparse.Namespace) -> FileRunStore:
    store = FileRunStore(args.runs_dir)
    store.prepare()
    return store
