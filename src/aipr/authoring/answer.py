"""What an answer of the agent to a make is worth: the paths it writes and the folder it makes."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from aipr.authoring.folder import FolderReader, read_in_temp_dir, unwritable_reason
from aipr.errors import UsageError
from aipr.jsonio import parse_agent_answer
from aipr.model import JsonObject
from aipr.ports import CandidateCheck, MakeCandidate
from aipr.resources import RESOURCE_DIRECTORIES, is_unsafe

ALLOWED_FILES = frozenset({"procedure.aip", "aipr.toml"})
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
    if path in ALLOWED_FILES or (len(parts) > 1 and parts[0] in writable):
        return None
    return f"{path}: path is not allowed"


def _normal(path: str) -> str:
    """The path as the folder spells it: `scripts/./a.py` and `scripts/a.py` are one file."""
    return PurePosixPath(path).as_posix()


def require_usable(given: Mapping[str, str], writable: Collection[str]) -> None:
    """Refuse given files and writable directories that no procedure folder can have."""
    if not set(writable) <= set(RESOURCE_DIRECTORIES):
        raise UsageError("writable may only name assets, references and scripts")
    seen: set[str] = set()
    for path in given:
        problem = path_problem(path)
        if problem is None and _normal(path) == "procedure.aip":
            problem = f"{path}: the agent writes it"
        if problem is None and _normal(path) in seen:
            problem = f"{path}: this file is given twice"
        if problem is not None:
            raise UsageError(problem)
        seen.add(_normal(path))
    reason = unwritable_reason(given)
    if reason is not None:
        raise UsageError(f"the given files cannot be written: {reason}")


def _files_of(text: str) -> Mapping[str, str] | None:
    answer = parse_agent_answer(text)
    files = answer.get("files") if answer else None
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        return None
    return {path: content for path, content in files.items() if isinstance(content, str)}


@dataclass(frozen=True)
class Reviewer:
    """Judges an answer: its paths first, then the folder it makes, then the caller's check."""

    given: Mapping[str, str]
    writable: frozenset[str]
    read: FolderReader
    check: CandidateCheck | None

    def review(self, text: str) -> Mapping[str, str] | Rejection:
        """The whole folder when the answer is accepted, else why it is not."""
        files = _files_of(text)
        if files is None:
            return Rejection((NOT_AN_ANSWER,), NOT_AN_ANSWER)
        bad = [problem for path in files if (problem := self._path_problem(path))]
        if bad:
            return Rejection(tuple(bad), "; ".join(bad))
        folder = {**self.given, **files}
        found = read_in_temp_dir(folder, self.read)
        if isinstance(found, str):
            return Rejection(tuple(found.splitlines()), found)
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

    def _path_problem(self, path: str) -> str | None:
        problem = path_problem(path, self.writable)
        if problem is not None:
            return problem
        if _normal(path) in {_normal(each) for each in self.given}:
            return f"{path}: this file is given"
        return None
