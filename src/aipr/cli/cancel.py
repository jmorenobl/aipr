"""aipr cancel: cancel a paused run, so that no answer to its pause is taken."""

import argparse
import json
from pathlib import Path

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("run_id")
    parser.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))


def _execute(args: argparse.Namespace) -> int:
    store = FileRunStore(args.runs_dir)
    result = api.cancel(store.load(args.run_id), store)
    print(json.dumps({"run_id": result.run_id, "done": False, "cancelled": True}))
    return EXIT_OK


COMMAND = Command("cancel a paused run", _configure, _execute)
