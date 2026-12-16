"""The files a procedure names, and whether a path may name one (pure, no I/O)."""

from collections.abc import Iterator
from dataclasses import dataclass

from aipr.model import Procedure, Step

RESOURCE_DIRECTORIES = ("assets", "references", "scripts")
OUTSIDE = "it is outside assets/, references/ and scripts/"
ABSENT = "the file does not exist"


@dataclass(frozen=True)
class Resource:
    """One path written in a Run_Script, Prompt or Use clause."""

    path: str
    line: int
    role: str
    """What the path is to the step, as a diagnostic words it: `is used in`."""
    step: str

    def diagnostic(self, reason: str) -> str:
        return (
            f"procedure.aip:{self.line}: error missing_file: "
            f"{self.path} {self.role} {self.step} but {reason}"
        )


def _of_step(step: Step) -> Iterator[Resource]:
    if step.script:
        yield Resource(step.script, step.script_line, "is the Run_Script of", step.name)
    if step.prompt_file:
        yield Resource(step.prompt_file, step.prompt_line, "is the Prompt of", step.name)
    for path, line in zip(step.uses, step.uses_lines, strict=True):
        yield Resource(path, line, "is used in", step.name)


def resources_of(procedure: Procedure) -> tuple[Resource, ...]:
    """Every resource by line; on one line: Run_Script, Prompt, then each Use as written."""
    found = (resource for step in procedure.steps for resource in _of_step(step))
    return tuple(sorted(found, key=lambda resource: resource.line))


def is_inside(path: str) -> bool:
    """Whether a path, as written, is under one of the resource directories."""
    first, *rest = path.split("/")
    return first in RESOURCE_DIRECTORIES and any(rest) and ".." not in rest and "\\" not in path
