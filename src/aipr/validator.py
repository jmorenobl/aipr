"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from collections.abc import Iterable, Iterator
from dataclasses import replace
from pathlib import PurePosixPath, PureWindowsPath
from typing import NoReturn

from aipr.availability import guaranteed_keys, produced_names
from aipr.declarations import no_such_field, standing_for
from aipr.errors import ProcedureError, config_diagnostic, diagnostic, folder_diagnostic
from aipr.loop_keys import body_keys, is_loop_path, unavailable, unknown_field
from aipr.loop_reads import (
    ANSWER_FIELDS,
    outer_items,
    over_problem,
    plain_until_problem,
    until_field_problem,
    until_problem,
    until_value_problem,
    watched_by_until,
)
from aipr.model import (
    ANSWER_TYPES,
    KIND_NAMES,
    LABELED_TYPES,
    LIST_TYPES,
    Config,
    Field,
    Loop,
    Procedure,
    Question,
)
from aipr.routes import answer_values
from aipr.validation.keys import (
    aggregation_sources,
    labeled_decision_answers,
    loop_keys_behind,
    produced_types,
    refuse_header,
    repeated_in_a_step,
    standing_sources,
    through_into_lists,
)


def _head_keys(procedure: Procedure, loop: Loop) -> set[str]:
    """What every path to `loop` carries; nothing when its body is not among the steps."""
    return guaranteed_keys(procedure).get(loop.steps[0], set())


def _refuse_until_on_loop_key(procedure: Procedure, loop: Loop) -> NoReturn:
    """A loop key is a plain value, once it is readable where the Until looks at it."""
    body = [procedure.step(name) for name in loop.steps]
    # A step of a nested loop would see the keys of a loop that is not running at this Until.
    point = next((step for step in body if step.loop == loop.name), body[0])
    behind = loop_keys_behind(procedure, point, guaranteed_keys(procedure)[point.name])
    problem = unknown_field(procedure, point, loop.until, behind)
    if problem:
        raise diagnostic(loop.line, f"unknown_field: {problem}")
    if loop.until not in behind | body_keys(procedure, point):
        why = unavailable(procedure, point, loop.until)
        raise diagnostic(loop.line, f"unavailable_key: {why}")
    raise _plain_until_error(loop)


def _plain_until_error(loop: Loop) -> ProcedureError:
    return diagnostic(loop.line, f"{plain_until_problem(loop)}")


def _check_until_key(
    procedure: Procedure, loop: Loop, watched: Loop, types_by_key: dict[str, set[str]]
) -> None:
    """Refuse an Until whose key is not produced or does not fit the way it is tested.

    `watched` is `loop` on the name its Until stands for; messages name it as `loop` writes it.
    """
    if watched.until_key not in types_by_key:
        raise diagnostic(
            loop.line,
            f"unknown_key: {loop.until} is the Until of Loop {loop.name} but no step produces it",
        )
    if watched.until_aggregation:
        # A Decide's or an Aggregate's key has no declared type: its fields are looked up below.
        kind = produced_types(procedure).get(watched.until_key)
        if kind is not None:
            refuse_header(loop, until_field_problem(loop, watched, kind))
        _check_until_aggregation(loop, watched, procedure)
        _check_until_decision_choice(loop, watched, procedure)
        return
    if not types_by_key[watched.until] & set(ANSWER_TYPES):
        raise _plain_until_error(loop)
    labeled = types_by_key[watched.until] & set(LABELED_TYPES)
    if labeled and not loop.until_operator:
        raise _comparison_required(loop, sorted(labeled)[0])


def _check_until_aggregation(loop: Loop, watched: Loop, procedure: Procedure) -> None:
    """Refuse an Until on an aggregation the Aggregate producing the key does not have."""
    producers = [step for step in procedure.steps if watched.until_key in produced_names(step)]
    names = {aggregation.name for step in producers for aggregation in step.aggregations}
    questions = {ask.name: ask.type for step in producers for ask in step.questions}
    if names:
        # Each aggregation is a true_or_false answer (spec 2.5).
        answers, noun = dict.fromkeys(names, "true_or_false"), "aggregation"
    else:
        answers, noun = questions, "question"
    member, _, field = watched.until_aggregation.partition(".")
    _refuse_missing_field(loop, member, set(answers), noun)
    _refuse_field_of_answer(loop, member, field, answers)


def _refuse_field_of_answer(loop: Loop, member: str, field: str, answers: dict[str, str]) -> None:
    """Refuse an Until on a field of a question or an aggregation: the answer is what it tests."""
    if field in ANSWER_FIELDS and answers:
        raise _plain_until_error(loop)
    if field and answers:
        raise diagnostic(
            loop.line, no_such_field(f"{loop.until_key}.{member}", answers[member], field)
        )


def _refuse_missing_field(loop: Loop, field: str, fields: set[str], noun: str) -> None:
    if fields and field not in fields:
        raise diagnostic(loop.line, f"unknown_field: {loop.until_key} has no {noun} {field}")


def _check_until(procedure: Procedure, loop: Loop, types_by_key: dict[str, set[str]]) -> None:
    if is_loop_path(procedure, loop.until):
        _refuse_until_on_loop_key(procedure, loop)
    refuse_header(loop, until_value_problem(procedure, loop))
    watched = replace(loop, until=watched_by_until(procedure, loop))
    if loop.until_key not in outer_items(procedure, loop):
        _check_until_key(procedure, loop, watched, types_by_key)
        refuse_header(loop, until_problem(procedure, loop, _head_keys(procedure, loop)))
    elif watched.until_key in types_by_key:
        # An item is there in every pass; a collected key nothing produces is the Collect's.
        _check_until_key(procedure, loop, watched, types_by_key)


def validate_loop_until(procedure: Procedure) -> None:
    """Refuse a loop header that names a key it cannot read, loop by loop in file order."""
    types_by_key: dict[str, set[str]] = {}
    for step in procedure.steps:
        for field in step.produces:
            types_by_key.setdefault(field.name, set()).add(field.type)
    for loop in sorted(procedure.loops, key=lambda each: each.line):
        if loop.form in ("over", "for"):
            refuse_header(loop, over_problem(procedure, loop, _head_keys(procedure, loop)))
        elif loop.form == "until":
            _check_until(procedure, loop, types_by_key)


def _check_until_decision_choice(loop: Loop, watched: Loop, procedure: Procedure) -> None:
    """Refuse an Until on a choice question of a Decide that does not compare it."""
    if loop.until_operator or watched.until not in labeled_decision_answers(procedure):
        return
    raise _comparison_required(loop, _decision_answer_type(procedure, watched.until))


def _comparison_required(loop: Loop, kind: str) -> ProcedureError:
    return diagnostic(
        loop.line,
        f"comparison_required: {loop.until} is a {kind}, "
        f"so the Until of Loop {loop.name} must compare it with == or !=",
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


def _answer_keys_of(procedure: Procedure, kind: str) -> set[str]:
    return {
        field.name
        for step in procedure.steps
        if step.kind == kind
        for field in step.produces
        if field.type in ANSWER_TYPES
    }


def _agent_answer_keys(procedure: Procedure) -> set[str]:
    keys = _answer_keys_of(procedure, "agent")
    return set(through_into_lists(procedure, dict.fromkeys(keys)))


def _whole_aggregate_culprits(procedure: Procedure) -> dict[str, str]:
    """For each whole Aggregate key, its first aggregation written as `<key>.<aggregation>`."""
    return {
        field.name: f"{field.name}.{step.aggregations[0].name}"
        for step in procedure.steps
        if step.kind == "aggregate" and step.aggregations
        for field in step.produces
    }


def _answers_without_confidence(procedure: Procedure) -> tuple[tuple[set[str], str, str], ...]:
    """The answer keys that carry no probability or confidence, with their code and description."""
    return (
        (_agent_answer_keys(procedure), "confidence_on_agent_answer", "an agent's answer"),
        (_answer_keys_of(procedure, "start"), "confidence_on_input", "an input"),
        (aggregation_sources(procedure), "confidence_on_aggregate", "an aggregation"),
    )


def _barred_sources(procedure: Procedure) -> list[tuple[int, str, str]]:
    """Every aggregation and Until that carries a probability bar.

    Each is (line, the name it asks about, the name as written).
    """
    barred = [
        (aggregation.line, stood or "", aggregation.source)
        for aggregation, stood in standing_sources(procedure)
        if aggregation.bar is not None
    ]
    barred += [
        (loop.line, watched_by_until(procedure, loop), loop.until)
        for loop in procedure.loops
        if loop.form == "until" and loop.until_bar
    ]
    return barred


def validate_aggregation_bars(procedure: Procedure) -> None:
    """Refuse a probability bar on an answer that an agent produced: it carries no probability."""
    unbarrable = _answers_without_confidence(procedure)
    whole = _whole_aggregate_culprits(procedure)
    for line, source, written in _barred_sources(procedure):
        culprit = whole.get(source, source)
        name = written if culprit == source else culprit
        for keys, code, description in unbarrable:
            if culprit in keys:
                raise diagnostic(
                    line, f"{code}: {name} is {description} and has no probability to bar"
                )


def validate_confidence_checks(procedure: Procedure) -> None:
    """Refuse a Confidence_Below on an answer that carries no confidence."""
    unchecked = _answers_without_confidence(procedure)
    for step in (s for s in procedure.steps if s.confidence_below is not None):
        loop = procedure.find_loop(step.loop)
        for key in step.reads:
            stood = standing_for(procedure, loop, key)
            for keys, code, description in unchecked:
                if stood in keys:
                    raise diagnostic(
                        step.confidence_line,
                        f"{code}: {key} is {description} and has no confidence to check",
                    )


def _keys_produced_as(procedure: Procedure, field_type: str) -> set[str]:
    return {
        field.name
        for step in procedure.steps
        for field in step.produces
        if field.type == field_type
    }


def _decision_answer_type(procedure: Procedure, answer: str) -> str:
    return labeled_decision_answers(procedure).get(answer, "choice")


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


def validate_unique_aggregations(procedure: Procedure) -> None:
    """Refuse an Aggregate step that names two aggregations alike."""
    for step, aggregation in repeated_in_a_step(procedure, lambda step: step.aggregations):
        raise diagnostic(
            aggregation.line,
            f"duplicate_aggregation: "
            f"the aggregation {aggregation.name} is already named in {step.name}",
        )


def validate_aggregations_present(procedure: Procedure) -> None:
    """Refuse an Aggregate step without an Aggregations block or without a Produce key."""
    for step in procedure.steps:
        if step.kind not in ("aggregate", "decide"):
            continue
        label = KIND_NAMES[step.kind]
        if step.kind == "aggregate" and not step.aggregations:
            raise diagnostic(
                step.line, f"missing_clause: Aggregate {step.name} has no aggregations"
            )
        if step.kind == "decide" and not step.questions:
            raise diagnostic(step.line, f"missing_clause: Decide {step.name} asks no question")
        if not step.produces:
            raise diagnostic(step.line, f"missing_clause: {label} {step.name} names no key")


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


def _read_covers(read: str, source: str) -> bool:
    """Whether a Read names the source itself or the key the source is a part of."""
    return source == read or source.startswith(f"{read}.")


def validate_aggregation_sources_read(procedure: Procedure) -> None:
    """Refuse an aggregation whose source key the Aggregate step does not Read."""
    for step in procedure.steps:
        for aggregation in step.aggregations:
            if not any(_read_covers(read, aggregation.source) for read in step.reads):
                raise diagnostic(
                    aggregation.line,
                    f"source_not_read: the source {aggregation.source} is not in Read",
                )


def _plain_keys(procedure: Procedure) -> set[str]:
    """Keys holding something other than an answer: plain values, lists, and so on."""
    plain = {
        field.name
        for step in procedure.steps
        if step.kind not in ("decide", "aggregate")
        for field in step.produces
        if field.type not in ANSWER_TYPES
    }
    return set(through_into_lists(procedure, dict.fromkeys(plain)))


def _members_by_key(procedure: Procedure) -> dict[str, tuple[str, dict[str, str]]]:
    """What a source may name after each decision or Aggregate key: the noun and each member's type.

    A decision's questions, also under a For's Into list; an Aggregate's aggregations, each a
    true_or_false answer (spec 2.5).
    """
    members: dict[str, tuple[str, dict[str, str]]] = {}
    for step in procedure.steps:
        for field in step.produces:
            if step.kind == "decide":
                members[field.name] = ("question", {ask.name: ask.type for ask in step.questions})
            elif step.kind == "aggregate":
                names = {each.name: "true_or_false" for each in step.aggregations}
                members[field.name] = ("aggregation", names)
    questions = {key: member for key, member in members.items() if member[0] == "question"}
    return members | through_into_lists(procedure, questions)


def _key_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each other key, also a For's Into list when it collects an answer."""
    produced = produced_types(procedure)
    answers = {key: kind for key, kind in produced.items() if kind in ANSWER_TYPES}
    return produced | through_into_lists(procedure, answers)


def _source_path_problem(
    source: str,
    written: str,
    members: dict[str, tuple[str, dict[str, str]]],
    key_types: dict[str, str],
) -> str:
    """What a source names that its key does not have, in the words of a Read; "" if nothing.

    `source` is the path with an item replaced by the key it holds; the message names the
    source as `written`. A field through a list is left to `validate_aggregation_plain_sources`.
    """
    base, _, rest = source.partition(".")
    name = written.partition(".")[0]
    if base in members and rest:
        noun, types = members[base]
        member, _, rest = rest.partition(".")
        if member not in types:
            return f"unknown_field: {name} has no {noun} {member}"
        name, kind = f"{name}.{member}", types[member]
    else:
        kind = key_types.get(base, "")
    field = rest.partition(".")[0]
    if not field or not kind or kind in LIST_TYPES:
        return ""
    if kind in ANSWER_TYPES and field in ANSWER_FIELDS:
        return ""
    return no_such_field(name, kind, field)


def validate_aggregation_source_paths(procedure: Procedure) -> None:
    """Refuse an aggregation over a question, an aggregation or a field its key does not have."""
    members, key_types = _members_by_key(procedure), _key_types(procedure)
    for aggregation, stood in standing_sources(procedure):
        written = aggregation.source
        if problem := _source_path_problem(stood or written, written, members, key_types):
            raise diagnostic(aggregation.line, problem)


def _is_inside_answer(answers: Iterable[str], source: str) -> bool:
    """Whether `source` goes past an answer into its value or confidence, as in ok.value."""
    base, _, field = source.rpartition(".")
    return field in ANSWER_FIELDS and base in answers


def validate_aggregation_plain_sources(procedure: Procedure) -> None:
    """Refuse an aggregation over a value that is not an answer, or over a field of one."""
    plain = _plain_keys(procedure)
    answers = through_into_lists(procedure, answer_values(procedure))
    for aggregation, stood in standing_sources(procedure):
        # An item is judged as the key it holds: an item that holds none is no answer.
        if (
            stood is None
            or stood.partition(".")[0] in plain
            or is_loop_path(procedure, stood)
            or _is_inside_answer(answers, stood)
        ):
            raise diagnostic(
                aggregation.line,
                f"condition_on_plain_value: "
                f"{aggregation.source} is not an answer and cannot be aggregated",
            )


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
