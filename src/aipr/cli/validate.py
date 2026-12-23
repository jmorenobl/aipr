"""aipr validate: check a procedure folder."""

import argparse
import json
from pathlib import Path

from aipr.cli.exits import EXIT_INVALID_PROCEDURE, EXIT_OK
from aipr.cli.options import Command
from aipr.errors import Diagnostic, ProcedureError, diagnostic_text
from aipr.loading.loader import load_folder
from aipr.model import JsonObject
from aipr.validation.warnings import procedure_warnings


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("folder", type=Path)
    parser.add_argument("--json", action="store_true")


def _diagnostic(found: Diagnostic) -> JsonObject:
    return {"severity": found.severity, "code": found.code, "message": found.message}


def _execute(args: argparse.Namespace) -> int:
    try:
        procedure, _config = load_folder(args.folder)
    except ProcedureError as error:
        if not args.json:
            raise
        report: JsonObject = {
            "ok": False,
            "diagnostics": [_diagnostic(found) for found in error.diagnostics],
        }
        print(json.dumps(report))
        return EXIT_INVALID_PROCEDURE
    warnings = procedure_warnings(procedure)
    if args.json:
        diagnostics = [_diagnostic(found) for found in warnings]
        print(json.dumps({"ok": True, "diagnostics": diagnostics}))
    else:
        for found in warnings:
            print(diagnostic_text(found))
        print(f"ok {procedure.name}: {len(procedure.steps)} steps")
    return EXIT_OK


COMMAND = Command("validate a procedure folder", _configure, _execute)
