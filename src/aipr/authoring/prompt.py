"""The prompt of one attempt of a make."""

from collections.abc import Collection, Sequence

from aipr.authoring.answer import ALLOWED_FILES
from aipr.authoring.language_reference import LANGUAGE_REFERENCE
from aipr.resources import RESOURCE_DIRECTORIES


def _given_line(given: Collection[str]) -> list[str]:
    if not given:
        return []
    names = ", ".join(given)
    return [
        "These files are already in the folder. "
        f"A step may name them; leave them out of your answer: {names}"
    ]


def _writable_line(writable: Collection[str]) -> list[str]:
    if set(writable) == set(RESOURCE_DIRECTORIES):
        return []
    directories = [f"{name}/" for name in RESOURCE_DIRECTORIES if name in writable]
    places = [*ALLOWED_FILES, *directories]
    return [f"Write only here, whatever is said above: {', '.join(places)}"]


def _decisions_line(decisions: bool) -> list[str]:
    if decisions:
        return []
    return [
        "There is no decision model: write no Decide, whatever is said above. "
        "Judge in a Task_Agent that produces a choice, a score or a true_or_false."
    ]


def build_prompt(
    description: str,
    context: Sequence[str],
    feedback: str | None,
    *,
    given: Collection[str] = (),
    writable: Collection[str] = RESOURCE_DIRECTORIES,
    decisions: bool = True,
) -> str:
    """The prompt of one attempt; `feedback` carries the previous rejection."""
    lines = [
        "Step: make",
        f"Description: {description}",
        LANGUAGE_REFERENCE,
        "",
        'Answer with one JSON object: {"files": {"<relative path>": "<content>"}}.',
        *_given_line(given),
        *_writable_line(writable),
        *_decisions_line(decisions),
        *context,
    ]
    if feedback:
        lines.append(f"The previous attempt was rejected: {feedback}")
    return "\n".join(lines)
