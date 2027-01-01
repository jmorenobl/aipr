"""aipr trace: print the steps a run executed."""

import argparse
import json
from pathlib import Path

from aipr.adapters import FileRunStore
from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command
from aipr.model import JsonObject
from aipr.views.trace import (
    format_entry,
    pause_lines,
    trace_entries,
    trace_view,
    version_fields,
    version_lines,
    waits_at,
)


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("run_id")
    parser.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    parser.add_argument("--step")
    parser.add_argument("--json", action="store_true")


def _execute(args: argparse.Namespace) -> int:
    record = FileRunStore(args.runs_dir).load(args.run_id)
    entries = trace_entries(record, args.step, allow_empty=waits_at(record, args.step))
    if args.json:
        report: JsonObject = {
            "run_id": args.run_id,
            **version_fields(record),
            "status": record.get("status"),
            "result": record.get("result"),
            "state": record.get("state"),
            "trace": [trace_view(entry) for entry in entries],
        }
        for key in ("failure", "resumes", "pause"):
            if key in record:
                report[key] = record[key]
        print(json.dumps(report))
    else:
        for line in version_lines(record):
            print(line)
        for entry in entries:
            print(format_entry(entry, detailed=args.step is not None))
        for line in pause_lines(record, args.step):
            print(line)
    return EXIT_OK


COMMAND = Command("print the steps a run executed", _configure, _execute)
