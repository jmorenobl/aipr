"""aipr make: ask an agent for a procedure folder until it validates."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from aipr.authoring.language_reference import LANGUAGE_REFERENCE
from aipr.errors import AgentUnavailableError, MakeFailedError
from aipr.jsonio import parse_agent_answer
from aipr.ports import PromptPort
from aipr.resources import RESOURCE_DIRECTORIES, is_unsafe

ALLOWED_FILES = frozenset({"procedure.aip", "aipr.toml"})
FolderValidator = Callable[[Mapping[str, str]], str | None]


@dataclass(frozen=True)
class MakeResult:
    """The files that validated and one trace line per attempt."""

    files: Mapping[str, str]
    log: tuple[str, ...]


def path_problem(path: str) -> str | None:
    """Why `path` may not be written, or None when it may."""
    parts = PurePosixPath(path).parts
    if not parts or is_unsafe(path):
        return f"{path}: path must be relative and stay inside the folder"
    if path in ALLOWED_FILES or (len(parts) > 1 and parts[0] in RESOURCE_DIRECTORIES):
        return None
    return f"{path}: path is not allowed"


def _answer_files(text: str) -> Mapping[str, str] | str:
    answer = parse_agent_answer(text)
    files = answer.get("files") if answer else None
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        return "the answer is not a JSON object with a files map of texts"
    return {path: content for path, content in files.items() if isinstance(content, str)}


@dataclass(frozen=True)
class Rejection:
    """Why an attempt was refused: the number of problems and the text sent back."""

    count: int
    text: str


def _rejection(text: str, validate: FolderValidator) -> tuple[Mapping[str, str], Rejection | None]:
    files = _answer_files(text)
    if isinstance(files, str):
        return {}, Rejection(1, files)
    bad = [problem for path in files if (problem := path_problem(path))]
    if bad:
        return {}, Rejection(len(bad), "; ".join(bad))
    diagnostics = validate(files)
    if diagnostics is None:
        return files, None
    return files, Rejection(len(diagnostics.splitlines()), diagnostics)


def build_prompt(description: str, context: Sequence[str], feedback: str | None) -> str:
    """The prompt of one attempt; `feedback` carries the previous rejection."""
    lines = [
        "Step: make",
        f"Description: {description}",
        LANGUAGE_REFERENCE,
        "",
        'Answer with one JSON object: {"files": {"<relative path>": "<content>"}}.',
        *context,
    ]
    if feedback:
        lines.append(f"The previous attempt was rejected: {feedback}")
    return "\n".join(lines)


def make_procedure(
    description: str,
    context: Sequence[str],
    agent: PromptPort,
    validate: FolderValidator,
    max_attempts: int,
) -> MakeResult:
    """Ask the agent up to `max_attempts` times; return the first answer that validates."""
    log: list[str] = []
    feedback: str | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            reply = agent.ask(build_prompt(description, context, feedback))
        except AgentUnavailableError as error:
            log.append(f"attempt {attempt}: {error}")
            raise MakeFailedError("\n".join(log)) from error
        files, rejection = _rejection(reply, validate)
        if rejection is None:
            log.append(f"attempt {attempt}: ok")
            return MakeResult(files, tuple(log))
        feedback = rejection.text
        noun = "error" if rejection.count == 1 else "errors"
        log.append(f"attempt {attempt}: {rejection.count} {noun}: {feedback}")
    raise MakeFailedError("\n".join(log))
