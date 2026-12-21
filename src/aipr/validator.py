"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from collections.abc import Iterator
from pathlib import PurePosixPath, PureWindowsPath

from aipr.errors import config_diagnostic, diagnostic, folder_diagnostic
from aipr.loop_reads import watched_by_until
from aipr.model import LABELED_TYPES, Config, Field, Procedure, Question
from aipr.validation.keys import (
    aggregation_sources,
    labeled_decision_answers,
    standing_sources,
    through_into_lists,
)


def _choice_labels(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    return {
        field.name: field.labels
        for step in procedure.steps
        for field in step.produces
        if field.type in LABELED_TYPES
    }


def _decision_labels(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    """The labels of each `<decision>.<question>` answer, also through For lists."""
    direct = {
        f"{field.name}.{ask.name}": ask.answer_labels
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
        for ask in step.questions
    }
    return through_into_lists(procedure, direct)


def _keys_produced_as(procedure: Procedure, field_type: str) -> set[str]:
    return {
        field.name
        for step in procedure.steps
        for field in step.produces
        if field.type == field_type
    }


def _labeled_keys(procedure: Procedure) -> dict[str, str]:
    """The labeled type of each key a step declares, also under a loop's Into list."""
    keys = {
        field.name: field.type
        for step in procedure.steps
        for field in step.produces
        if field.type in LABELED_TYPES
    }
    return through_into_lists(procedure, keys)


def _labeled_culprit(
    source: str, labeled_keys: dict[str, str], answers: dict[str, str]
) -> tuple[str, str]:
    """The labeled answer an aggregation source names and its type; empty when it names none."""
    if source in labeled_keys:
        return source, labeled_keys[source]
    prefix = f"{source}."
    named = next((answer for answer in answers if answer.startswith(prefix)), source)
    return (named, answers[named]) if named in answers else ("", "")


def _as_written(source: str, stood: str, culprit: str) -> str:
    """The culprit found under the key an item stands for, named again by the item as written.

    A source that starts with no item stands for itself, and the culprit comes back as it is.
    """
    item = source.partition(".")[0]
    return f"{item}{culprit.removeprefix(stood.partition('.')[0])}"


def validate_choice_comparisons(procedure: Procedure) -> None:
    """Refuse an aggregation over a labeled answer that does not say which label it compares."""
    labeled_keys = _labeled_keys(procedure)
    answers = labeled_decision_answers(procedure)
    for aggregation, stood in standing_sources(procedure):
        if aggregation.operator or stood is None:
            continue
        culprit, kind = _labeled_culprit(stood, labeled_keys, answers)
        if culprit:
            raise diagnostic(
                aggregation.line,
                f"comparison_required: {_as_written(aggregation.source, stood, culprit)} "
                f"is a {kind} and needs == or != with a label",
            )


def _answer_label_maps(procedure: Procedure) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """The labels of every choice answer, and the names of every true_or_false answer."""
    labels = _choice_labels(procedure)
    boolean_keys = _keys_produced_as(procedure, "true_or_false")
    boolean_keys |= aggregation_sources(procedure)
    for answer, answer_labels in _decision_labels(procedure).items():
        if answer_labels == ("true", "false"):
            boolean_keys.add(answer)
        else:
            labels[answer] = answer_labels
    boolean_keys.update(through_into_lists(procedure, dict.fromkeys(boolean_keys)))
    return through_into_lists(procedure, labels), boolean_keys


def _label_mismatch(
    source: str,
    written: str,
    value: str,
    labels: dict[str, tuple[str, ...]],
    boolean_keys: set[str],
) -> str:
    """Why comparing `source` with `value` is wrong, or an empty string when it is fine."""
    if source in labels and value not in labels[source]:
        return f"{value} is not a label of {written} ({', '.join(labels[source])})"
    if source in boolean_keys and value not in ("true", "false"):
        return f"{written} is true_or_false and compares with true or false, not {value}"
    return ""


def _answers_by_decision(procedure: Procedure) -> dict[str, list[str]]:
    """The `<decision>.<question>` names of each key a decision produces.

    A For's Into list that collects a decision's key stands for the same questions.
    """
    questions = {
        field.name: [ask.name for ask in step.questions]
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
    }
    through = through_into_lists(procedure, questions)
    return {key: [f"{key}.{name}" for name in names] for key, names in through.items()}


def _label_comparisons(procedure: Procedure) -> Iterator[tuple[int, str, str, str]]:
    """Every aggregation or Until that compares.

    Each is (line, the answer it asks about, the answer as written, compared value).
    """
    decisions = _answers_by_decision(procedure)
    for aggregation, stood in standing_sources(procedure):
        if aggregation.operator and stood is not None:
            for source in decisions.get(stood, [stood]):
                written = _as_written(aggregation.source, stood, source)
                yield aggregation.line, source, written, aggregation.value
    for loop in procedure.loops:
        if loop.form == "until" and loop.until_operator:
            yield loop.line, watched_by_until(procedure, loop), loop.until, loop.until_value


def validate_comparison_labels(procedure: Procedure) -> None:
    """Refuse a comparison with a label the choice lacks, or a true_or_false with a non-boolean."""
    labels, boolean_keys = _answer_label_maps(procedure)
    for line, source, written, value in _label_comparisons(procedure):
        problem = _label_mismatch(source, written, value, labels, boolean_keys)
        if problem:
            raise diagnostic(line, f"unknown_label: {problem}")


_MIN_CHOICE_LABELS = 2


def _label_problem(question: Question) -> str:
    """Why a question's labels are wrong, or an empty string when they are fine."""
    labels = question.labels
    if question.type == "true_or_false" and labels:
        return "a true_or_false question takes no labels"
    if question.type in LABELED_TYPES and len(labels) < _MIN_CHOICE_LABELS:
        return f"a {question.type} question needs at least two labels"
    if len(set(labels)) != len(labels):
        return "a label is repeated"
    return ""


def validate_question_labels(procedure: Procedure) -> None:
    """Refuse a question whose labels do not fit its type."""
    for step in procedure.steps:
        if step.kind not in ("decide", "aggregate"):
            _check_key_labels(step.produces)
        seen: set[str] = set()
        for question in step.questions:
            problem = _label_problem(question)
            if problem:
                raise diagnostic(question.line, f"question_labels: {question.name}: {problem}")
            if question.name in seen:
                raise diagnostic(question.line, f"duplicate_question: {question.name}")
            seen.add(question.name)
            _check_criteria_labels(question)


def _check_key_labels(fields: tuple[Field, ...]) -> None:
    """Refuse a declared choice or score key with too few or repeated labels."""
    for field in fields:
        problem = ""
        if field.type not in LABELED_TYPES:
            if field.labels:
                article = "an" if field.type in ("integer", "object") else "a"
                problem = f"{article} {field.type} key takes no labels"
        elif len(field.labels) < _MIN_CHOICE_LABELS:
            problem = f"a {field.type} key needs at least two labels"
        elif len(set(field.labels)) != len(field.labels):
            problem = "a label is repeated"
        if problem:
            raise diagnostic(field.line, f"question_labels: {field.name}: {problem}")


def _check_criteria_labels(question: Question) -> None:
    """Refuse a criterion written for a label the question does not have."""
    for (label, _text), line in zip(question.criteria, question.criteria_lines, strict=False):
        if label not in question.answer_labels:
            raise diagnostic(line, f"unknown_label: {label}")


def _is_unsafe(path: str) -> bool:
    posix = PurePosixPath(path)
    windows = PureWindowsPath(path)
    return (
        posix.is_absolute()
        or windows.is_absolute()
        or bool(windows.drive)
        or ".." in posix.parts
        or ".." in windows.parts
    )


def validate_requires_declared(procedure: Procedure) -> None:
    """Refuse a procedure that runs a script but declares no Requires in its header."""
    first = next((step for step in procedure.steps if step.kind == "script"), None)
    if first is None or procedure.requires:
        return
    raise diagnostic(
        first.line,
        f"missing_requires: Execute {first.name} runs a "
        "script, but the header declares no Requires; add Requires <interpreter> <version>, "
        "such as Requires python 3.10",
    )


def validate_safe_checks(config: Config) -> None:
    """Refuse a check path that is absolute or climbs out with '..'."""
    for name, settings in config.steps:
        for check in settings.checks:
            if _is_unsafe(check):
                raise config_diagnostic(
                    f"unsafe_path: {check} in {name} must be relative to the procedure folder"
                )


def procedure_warnings(procedure: Procedure) -> tuple[str, ...]:
    """Warnings and infos for a valid procedure, by line.

    Each is "procedure.aip:<line>: <severity> <code>: <text>".
    """
    warnings = [
        (
            step.line,
            f"warning decide_reads_nothing: Decide {step.name} has no Read, "
            "so the model judges nothing but its questions",
        )
        for step in procedure.steps
        if step.kind == "decide" and not step.reads
    ]
    infos = [
        (line, f"info unused_name: {name} is a named string, but nothing uses it")
        for name, line in procedure.unused_strings
    ]
    return tuple(f"procedure.aip:{line}: {text}" for line, text in sorted(warnings + infos))


def validate_config(procedure: Procedure, config: Config) -> None:
    """Refuse an aipr.toml that configures a step that is not a Task_Agent."""
    agents = {step.name for step in procedure.steps if step.kind == "agent"}
    for name, _ in config.steps:
        if name not in agents:
            raise folder_diagnostic(f"unknown_step: aipr.toml: {name} is not a Task_Agent step")
