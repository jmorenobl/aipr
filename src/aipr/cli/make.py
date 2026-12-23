"""aipr make: have an agent write a procedure folder."""

import argparse
from pathlib import Path

from aipr.adapters.processes import SubprocessPrompt
from aipr.adapters.workspace import require_free_folder, validate_in_temp_dir, write_files
from aipr.authoring.make import make_procedure
from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command, at_least_one, command_line
from aipr.errors import MakeFailedError, UsageError
from aipr.loading.text import decode_text, not_text_reason

DEFAULT_MAKE_ATTEMPTS = 5


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("description")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--agent-cmd", type=command_line, required=True)
    parser.add_argument("--context", type=Path, action="append", default=[])
    parser.add_argument(
        "--max-attempts", type=at_least_one("--max-attempts"), default=DEFAULT_MAKE_ATTEMPTS
    )


def _read_context(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise UsageError(f"cannot read context file {path}") from error
    try:
        text = decode_text(data)
    except UnicodeDecodeError as error:
        reason = not_text_reason(data, error)
        raise UsageError(f"cannot read context file {path}: {reason}") from error
    return f"Context {path}:\n{text}"


def _execute(args: argparse.Namespace) -> int:
    out: Path = args.out
    require_free_folder(out)
    context = [_read_context(path) for path in args.context]
    result = make_procedure(
        args.description,
        context,
        SubprocessPrompt(args.agent_cmd),
        validate_in_temp_dir,
        args.max_attempts,
    )
    try:
        write_files(out, result.files)
    except OSError as error:
        raise MakeFailedError(f"cannot write {out}: {error}") from error
    for line in result.log:
        print(line)
    for relative in result.files:
        print(f"wrote {out / relative}")
    return EXIT_OK


COMMAND = Command("have an agent write a procedure folder", _configure, _execute)
