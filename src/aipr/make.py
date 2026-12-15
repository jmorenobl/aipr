"""aipr make: ask an agent for a procedure folder until it validates."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from aipr.errors import MakeFailedError
from aipr.jsonio import parse_agent_answer
from aipr.ports import AgentPort

ALLOWED_FILES = frozenset({"procedure.aip", "aipr.toml"})
ALLOWED_FOLDERS = frozenset({"assets", "references", "scripts"})
LANGUAGE_REFERENCE = (
    "An AIP procedure is a procedure.aip file: a Procedure header followed by steps "
    "(Start, Task_Agent, Execute, Route, End), each step naming its Next_Step; "
    "an Execute step names its script on a Run_Script line. "
    "A procedure with an Execute step declares Requires python <version> in the header, "
    "under the Procedure line. "
    "Scripts go under scripts/, assets under assets/, references under references/."
)

FolderValidator = Callable[[Mapping[str, str]], str | None]


@dataclass(frozen=True)
class MakeResult:
    """The files that validated and one trace line per attempt."""

    files: Mapping[str, str]
    log: tuple[str, ...]


def path_problem(path: str) -> str | None:
    """Why `path` may not be written, or None when it may."""
    parts = PurePosixPath(path).parts
    if path.startswith("/") or ".." in parts or not parts:
        return f"{path}: path must be relative and stay inside the folder"
    if path in ALLOWED_FILES or (len(parts) > 1 and parts[0] in ALLOWED_FOLDERS):
        return None
    return f"{path}: path is not allowed"


def _answer_files(text: str) -> Mapping[str, str] | str:
    answer = parse_agent_answer(text)
    files = answer.get("files") if answer else None
    if not isinstance(files, dict) or not all(isinstance(v, str) for v in files.values()):
        return "the answer is not a JSON object with a files map of texts"
    return {path: content for path, content in files.items() if isinstance(content, str)}


def _problem(text: str, validate: FolderValidator) -> tuple[Mapping[str, str], str | None]:
    files = _answer_files(text)
    if isinstance(files, str):
        return {}, files
    bad = [problem for path in files if (problem := path_problem(path))]
    if bad:
        return {}, "; ".join(bad)
    return files, validate(files)


def build_prompt(description: str, context: Sequence[str], feedback: str | None) -> str:
    """The prompt of one attempt; `feedback` carries the previous rejection."""
    lines = [
        "Step: make",
        f"Description: {description}",
        LANGUAGE_REFERENCE,
        'Answer with one JSON object: {"files": {"<relative path>": "<content>"}}.',
        *context,
    ]
    if feedback:
        lines.append(f"The previous attempt was rejected: {feedback}")
    return "\n".join(lines)


def make_procedure(
    description: str,
    context: Sequence[str],
    agent: AgentPort,
    validate: FolderValidator,
    max_attempts: int,
) -> MakeResult:
    """Ask the agent up to `max_attempts` times; return the first answer that validates."""
    log: list[str] = []
    feedback: str | None = None
    for attempt in range(1, max_attempts + 1):
        files, feedback = _problem(
            agent.ask(build_prompt(description, context, feedback)), validate
        )
        if feedback is None:
            log.append(f"attempt {attempt}: ok")
            return MakeResult(files, tuple(log))
        count = len(feedback.splitlines())
        noun = "error" if count == 1 else "errors"
        log.append(f"attempt {attempt}: {count} {noun}: {feedback}")
    raise MakeFailedError("\n".join(log))
