"""Command line entry point of aipr: the composition root, one module per command."""

from collections.abc import Mapping

from aipr.cli import bench, cancel, graph, make, resume, run, trace, validate
from aipr.cli.exits import EXIT_INVALID_PROCEDURE, EXIT_RUN_FAILED, EXIT_USAGE
from aipr.cli.options import Command, Parser
from aipr.errors import AiprError, RunFailedError, UsageError

_COMMANDS: Mapping[str, Command] = {
    "run": run.COMMAND,
    "resume": resume.COMMAND,
    "cancel": cancel.COMMAND,
    "validate": validate.COMMAND,
    "graph": graph.COMMAND,
    "make": make.COMMAND,
    "trace": trace.COMMAND,
    "bench": bench.COMMAND,
}


def _build_parser() -> Parser:
    parser = Parser(prog="aipr")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, command in _COMMANDS.items():
        command.configure(commands.add_parser(name, help=command.help))
    return parser


def _exit_code(error: AiprError) -> int:
    if isinstance(error, UsageError):
        return EXIT_USAGE
    if isinstance(error, RunFailedError):
        return EXIT_RUN_FAILED
    return EXIT_INVALID_PROCEDURE


def _printable(error: AiprError) -> str:
    """The message with what UTF-8 cannot write escaped: a damaged file can hold such text."""
    return str(error).encode("utf-8", "backslashreplace").decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    """Run aipr with the given arguments (without the program name) and return the exit code."""
    try:
        args = _build_parser().parse_args(argv)
        return _COMMANDS[args.command].execute(args)
    except AiprError as error:
        print(_printable(error))
        return _exit_code(error)
