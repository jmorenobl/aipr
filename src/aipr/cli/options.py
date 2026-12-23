"""What the commands share when they read their arguments."""

import argparse
import shlex
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from aipr.errors import UsageError
from aipr.jsonio import parse_object
from aipr.model import JsonObject

DEFAULT_MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Command:
    """One command of aipr: its help, the arguments it takes and what it does with them."""

    help: str
    configure: Callable[[argparse.ArgumentParser], None]
    execute: Callable[[argparse.Namespace], int]


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def command_line(text: str) -> str:
    if not text.strip():
        raise argparse.ArgumentTypeError("the agent command must not be empty")
    try:
        shlex.split(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"--agent-cmd is not a valid command: {error}") from None
    return text


def at_least_one(option: str) -> Callable[[str], int]:
    """An argparse type for a whole number of at least 1, named `option` in its message."""

    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid int value: {text!r}") from None
        if value < 1:
            raise argparse.ArgumentTypeError(f"{option} must be at least 1")
        return value

    return parse


def add_agent_options(command: argparse.ArgumentParser) -> None:
    """The options of a command that runs an agent: its command, the runs folder, the attempts."""
    command.add_argument("--agent-cmd", type=command_line, required=True)
    command.add_argument("--runs-dir", type=Path, default=Path(".aipr-runs"))
    command.add_argument(
        "--max-attempts", type=at_least_one("--max-attempts"), default=DEFAULT_MAX_ATTEMPTS
    )


def add_run_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("folder", type=Path)
    command.add_argument("--inputs", default="{}")
    add_agent_options(command)


def inputs_of(args: argparse.Namespace) -> JsonObject:
    inputs = parse_object(args.inputs)
    if inputs is None:
        raise UsageError("--inputs must be a JSON object")
    return inputs
