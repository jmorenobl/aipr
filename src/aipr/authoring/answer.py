"""What an answer of the agent to a make is worth: the paths it writes and the folder it makes."""

from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from aipr.authoring.folder import FolderReader, read_in_temp_dir, unwritable_reason
from aipr.errors import ProcedureError, UsageError
from aipr.jsonio import parse_agent_answer
from aipr.language.lexer import plain_newlines
from aipr.language.parser import parse_config
from aipr.model import JsonObject
from aipr.ports import CandidateCheck, MakeCandidate
from aipr.resources import RESOURCE_DIRECTORIES, is_unsafe

ALLOWED_FILES = ("procedure.aip", "aipr.toml")
NOT_AN_ANSWER = "the answer is not a JSON object with a files map of texts"


@dataclass(frozen=True)
class Rejection:
    """Why an attempt was refused: each problem, and the text that goes back to the agent."""

    problems: tuple[str, ...]
    text: str

    @property
    def count(self) -> int:
        return len(self.problems)


def path_problem(path: str, writable: Collection[str] = RESOURCE_DIRECTORIES) -> str | None:
    """Why `path` may not be written, or None when it may."""
    parts = PurePosixPath(path).parts
    if not parts or is_unsafe(path):
        return f"{path}: path must be relative and stay inside the folder"
    if path not in ALLOWED_FILES and (len(parts) == 1 or parts[0] not in writable):
        return f"{path}: path is not allowed"
    return f"{path}: write the path with /" if "\\" in path else None


def _normal(path: str) -> str:
    """The path as the folder spells it: `scripts/./a.py` and `scripts/a.py` are one file."""
    return PurePosixPath(path).as_posix()


def plain_files(files: Mapping[str, str]) -> dict[str, str]:
    """`files` under their plain paths."""
    return {_normal(path): content for path, content in files.items()}


def _require_readable_config(text: str) -> None:
    try:
        parse_config(plain_newlines(text))
    except ProcedureError as error:
        raise UsageError(str(error)) from error


def _path_problems(
    paths: Iterable[str], writable: Collection[str], reserved: Mapping[str, str], repeated: str
) -> Iterator[str]:
    """One problem per refused path, each judged as it was written.

    `reserved` says why a plain path is taken, and `repeated` what to say of a file named again.
    """
    taken = dict(reserved)
    for path in paths:
        problem = path_problem(path, writable)
        if problem is None and _normal(path) in taken:
            problem = f"{path}: {taken[_normal(path)]}"
        if problem is None:
            taken[_normal(path)] = repeated
        else:
            yield problem


def require_usable(given: Mapping[str, str], writable: Collection[str]) -> None:
    """Refuse given files and writable directories that no procedure folder can have."""
    if not set(writable) <= set(RESOURCE_DIRECTORIES):
        raise UsageError("writable may only name assets, references and scripts")
    reserved = {"procedure.aip": "the agent writes it"}
    problems = _path_problems(given, RESOURCE_DIRECTORIES, reserved, "this file is given twice")
    first = next(problems, None)
    if first is not None:
        raise UsageError(first)
    reason = unwritable_reason(given)
    if reason is not None:
        raise UsageError(f"the given files cannot be written: {reason}")
    if "aipr.toml" in given:
        _require_readable_config(given["aipr.toml"])


def decide_steps(graph: JsonObject) -> list[str]:
    """The names of the steps that a decision model answers."""
    nodes = graph.get("nodes")
    if not isinstance(nodes, list):
        return []
    return [
        str(node["id"]) for node in nodes if isinstance(node, dict) and node["kind"] == "decide"
    ]


def _files_of(text: str) -> Mapping[str, str] | None:
    answer = parse_agent_answer(text)
    files = answer.get("files") if answer else None
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        return None
    return {path: content for path, content in files.items() if isinstance(content, str)}


def _undecidable(step: str) -> str:
    return f"{step} is a Decide and there is no decision model: judge in a Task_Agent"


@dataclass(frozen=True)
class Reviewer:
    """Judges an answer: its paths, the folder it makes, its Decide steps, the caller's check."""

    given: Mapping[str, str]
    writable: frozenset[str]
    read: FolderReader
    check: CandidateCheck | None
    decisions: bool = True

    def review(self, text: str) -> Mapping[str, str] | Rejection:
        """The whole folder when the answer is accepted, else why it is not."""
        files = _files_of(text)
        if files is None:
            return Rejection((NOT_AN_ANSWER,), NOT_AN_ANSWER)
        reserved = dict.fromkeys(self.given, "this file is given")
        bad = tuple(_path_problems(files, self.writable, reserved, "this file is written twice"))
        if bad:
            return Rejection(bad, "; ".join(bad))
        folder = {**self.given, **plain_files(files)}
        found = read_in_temp_dir(folder, self.read)
        if isinstance(found, str):
            return Rejection(tuple(found.splitlines()), found)
        undecidable = () if self.decisions else tuple(map(_undecidable, decide_steps(found)))
        if undecidable:
            return Rejection(undecidable, "\n".join(undecidable))
        return self._checked(folder, found)

    def _checked(
        self, folder: Mapping[str, str], graph: JsonObject
    ) -> Mapping[str, str] | Rejection:
        if self.check is None:
            return folder
        given = self.check.problems(MakeCandidate(files=dict(folder), graph=graph))
        if isinstance(given, str):
            raise TypeError("the check must return a sequence of problems, not one string")
        problems = tuple(given)
        if not all(problems):
            raise ValueError("the check returned an empty problem")
        return Rejection(problems, "\n".join(problems)) if problems else folder
