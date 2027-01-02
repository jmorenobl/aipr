"""aipr make: have an agent write a procedure folder."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters.processes import SubprocessAgent
from aipr.adapters.workspace import require_free_folder
from aipr.authoring.answer import Rejection
from aipr.authoring.folder import write_files
from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command, at_least_one, command_line
from aipr.errors import MakeFailedError, UsageError
from aipr.loading.text import decode_text, not_text_reason
from aipr.ports import MakeAttempt

DEFAULT_MAKE_ATTEMPTS = 5


def _configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("description")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--agent-cmd", type=command_line, required=True)
    parser.add_argument("--context", type=Path, action="append", default=[])
    parser.add_argument("--no-decisions", action="store_true")
    parser.add_argument(
        "--max-attempts", type=at_least_one("--max-attempts"), default=DEFAULT_MAKE_ATTEMPTS
    )


def _read_context(path: Path) -> api.MakeContext:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise UsageError(f"cannot read context file {path}") from error
    try:
        text = decode_text(data)
    except UnicodeDecodeError as error:
        reason = not_text_reason(data, error)
        raise UsageError(f"cannot read context file {path}: {reason}") from error
    return api.MakeContext(name=str(path), text=text)


def _log_line(attempt: MakeAttempt, rejection: Rejection | None) -> str:
    if rejection is None:
        return f"attempt {attempt.number}: ok"
    if not attempt.answered:
        return f"attempt {attempt.number}: {rejection.text}"
    noun = "error" if rejection.count == 1 else "errors"
    return f"attempt {attempt.number}: {rejection.count} {noun}: {rejection.text}"


def _tell_missing_model(folder: Path) -> None:
    """Say that the procedure cannot run yet, when it has a Decide and no model for it."""
    made = api.content_of(api.load(folder))
    names = ", ".join(step.name for step in made.procedure.steps if step.kind == "decide")
    if names and made.config.decision_model is None:
        print(f"{folder} needs a decision model ({names}): set decision_model in aipr.toml")


def _execute(args: argparse.Namespace) -> int:
    out: Path = args.out
    require_free_folder(out)
    context = tuple(_read_context(path) for path in args.context)
    outcome = api.make_outcome(
        args.description,
        api.MakePorts(agent=SubprocessAgent(args.agent_cmd)),
        api.MakeOptions(
            context=context,
            decisions=not args.no_decisions,
            max_attempts=args.max_attempts,
        ),
    )
    result = outcome.result
    log = [
        _log_line(attempt, rejection)
        for attempt, rejection in zip(result.attempts, outcome.rejections, strict=True)
    ]
    if result.status != "made":
        raise MakeFailedError("\n".join(log))
    try:
        write_files(out, result.files)
    except OSError as error:
        raise MakeFailedError(f"cannot write {out}: {error}") from error
    for line in log:
        print(line)
    for relative in result.files:
        print(f"wrote {out / relative}")
    _tell_missing_model(out)
    return EXIT_OK


COMMAND = Command("have an agent write a procedure folder", _configure, _execute)
