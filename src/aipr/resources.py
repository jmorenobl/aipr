"""The files a procedure names, and whether a path may name one (pure, no I/O)."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath

from aipr.errors import Diagnostic, line_diagnostic
from aipr.model import Procedure, Step

RESOURCE_DIRECTORIES = ("assets", "references", "scripts")
OUTSIDE = "it is outside assets/, references/ and scripts/"
ABSENT = "the file does not exist"
NOT_TEXT = "it is not UTF-8 text: aipr reads a prompt file and an asset as text"
_SCRIPT_ROLE = "is the Run_Script of"
_PROMPT_ROLE = "is the Prompt of"
_USE_ROLE = "is used in"


def is_asset(path: str) -> bool:
    """Whether a Use path names an asset, whose content the step is handed."""
    return path.startswith("assets/")


@dataclass(frozen=True)
class Resource:
    """One path written in a Run_Script, Prompt or Use clause."""

    path: str
    line: int
    role: str
    """What the path is to the step, as a diagnostic words it: `is used in`."""
    step: str

    @property
    def is_read_as_text(self) -> bool:
        """Whether aipr reads the file: a script is launched and a reference only named."""
        return self.role == _PROMPT_ROLE or (self.role == _USE_ROLE and is_asset(self.path))

    def diagnostic(self, reason: str, code: str = "missing_file") -> Diagnostic:
        return line_diagnostic(
            self.line, f"{code}: {self.path} {self.role} {self.step} but {reason}"
        )


def _of_step(step: Step) -> Iterator[Resource]:
    if step.script:
        yield Resource(step.script, step.script_line, _SCRIPT_ROLE, step.name)
    if step.prompt_file:
        yield Resource(step.prompt_file, step.prompt_line, _PROMPT_ROLE, step.name)
    for path, line in zip(step.uses, step.uses_lines, strict=True):
        yield Resource(path, line, _USE_ROLE, step.name)


def resources_of(procedure: Procedure) -> tuple[Resource, ...]:
    """Every resource by line; on one line: Run_Script, Prompt, then each Use as written."""
    found = (resource for step in procedure.steps for resource in _of_step(step))
    return tuple(sorted(found, key=lambda resource: resource.line))


def is_unsafe(path: str) -> bool:
    """Whether a path is absolute or climbs out with '..', read as POSIX and as Windows."""
    posix = PurePosixPath(path)
    windows = PureWindowsPath(path)
    return (
        posix.is_absolute()
        or windows.is_absolute()
        or bool(windows.drive)
        or ".." in posix.parts
        or ".." in windows.parts
    )


def is_inside(path: str) -> bool:
    """Whether a path, as written, is under one of the resource directories."""
    first, *rest = path.split("/")
    return first in RESOURCE_DIRECTORIES and any(rest) and ".." not in rest and "\\" not in path
