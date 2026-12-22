"""Checks of what each step reads, its declared types and the keys End returns; pure, no I/O."""

from collections.abc import Iterator

from aipr.errors import ProcedureError, diagnostic
from aipr.model import ANSWER_TYPES, CONTINUE_TARGET, KindName, Loop, Procedure, Step
from aipr.paths import last_word
from aipr.templates import interpolated_paths
from aipr.validation.availability import guaranteed_keys, into_keys, produced_names
from aipr.validation.declarations import (
    declaration_problems,
    no_such_field,
    standing_for,
    typed_read_problems,
)
from aipr.validation.keys import loop_keys_behind, produced_types, refuse_header
from aipr.validation.loop_keys import (
    body_keys,
    is_loop_path,
    name_problem,
    unavailable,
    unknown_field,
)
from aipr.validation.loop_reads import answer_field_base, collect_problem


def _items_at(procedure: Procedure, step: Step) -> set[str]:
    """The items of the loops whose body holds `step`."""
    return {loop.item for loop in procedure.loops if loop.item and step.name in loop.steps}


def _loop_keys(procedure: Procedure, step: Step) -> set[str]:
    """What the body of a loop lets `step` read: the loop keys and the Over item."""
    return _items_at(procedure, step) | body_keys(procedure, step)


def validate_reads(procedure: Procedure) -> None:
    """Refuse a step that reads a key no step produces.

    A key produced later or on another branch is left to `validate_reads_available`.
    """
    produced = set[str]().union(*(produced_names(step) for step in procedure.steps))
    produced |= into_keys(procedure)
    aggregate_keys = _keys_produced_by_kind(procedure, "aggregate")
    decision_keys = _keys_produced_by_kind(procedure, "decide")
    available = guaranteed_keys(procedure)
    for step in procedure.steps:
        known = produced | _loop_keys(procedure, step)
        _refuse_ambiguous_reads(step)
        _refuse_unknown_loop_fields(
            procedure, step, loop_keys_behind(procedure, step, available[step.name])
        )
        loop = procedure.find_loop(step.loop)
        for key, line in _reads_with_lines(step):
            # An item is asked about as the key it holds; one that holds no known key, as written.
            held = standing_for(procedure, loop, key)
            stood = held or key
            _refuse_field_of_plain_key(procedure, key, held, line)
            names = {key, _answer_field_base(key), stood, _answer_field_base(stood)}
            if not names & known and not is_loop_path(procedure, key):
                problem = _unproduced_read(
                    procedure, step, key, stood, aggregate_keys, decision_keys
                )
                raise diagnostic(line, f"{problem}")


def _refuse_first(problems: Iterator[tuple[int, str]]) -> None:
    for line, problem in problems:
        raise diagnostic(line, f"{problem}")


def validate_declared_types(procedure: Procedure) -> None:
    """Refuse a name declared with two types, at the later declaration."""
    _refuse_first(declaration_problems(procedure))


def validate_typed_reads(procedure: Procedure) -> None:
    """Refuse a Read that writes a type its key does not have."""
    _refuse_first(typed_read_problems(procedure))


def _refuse_unknown_loop_fields(procedure: Procedure, step: Step, behind: set[str]) -> None:
    """Refuse a read, from Read or from a template, of a field a loop key does not have."""
    for key, line in _reads_with_lines(step):
        problem = unknown_field(procedure, step, key, behind)
        if problem:
            raise diagnostic(line, f"unknown_field: {problem}")


def _refuse_field_of_plain_key(
    procedure: Procedure, key: str, stood: str | None, line: int
) -> None:
    """Refuse `<key>.<field>` when the key `stood` for it is a plain value, not an answer.

    An item that holds no known key (`stood` is None) is the item's own, whatever a step
    produces under its name.
    """
    if stood is None:
        return
    base, _, field = stood.partition(".")
    if not field:
        return
    # What a For collects into its list is a list, whatever it collects: it has no fields.
    kind = "list" if base in into_keys(procedure) else produced_types(procedure).get(base)
    if kind is None or kind in ANSWER_TYPES:
        return
    problem = no_such_field(key.partition(".")[0], kind, field)
    raise diagnostic(line, f"{problem}")


def _refuse_ambiguous_reads(step: Step) -> None:
    """Refuse two different reads of one step that reach it under the same last word."""
    first_by_word: dict[str, str] = {}
    for key in step.reads:
        word = last_word(key)
        earlier = first_by_word.setdefault(word, key)
        if earlier != key:
            raise diagnostic(
                step.reads_line,
                f"ambiguous_read: {earlier} and {key} both reach {step.name} as {word}",
            )


def _answer_field_base(key: str) -> str:
    """The key an answer's `<key>.value` or `<key>.confidence` read belongs to, else the read."""
    return answer_field_base(key) or key


def _templates_of(step: Step) -> list[tuple[str, int]]:
    """Each template of `step` with its line: a Task_Agent's prompt or a Decide's questions.

    A loaded Task_Agent holds its prompt as `instruction`, read from the Prompt file if any.
    """
    if step.kind == "agent":
        return [(step.instruction, step.prompt_line if step.prompt_file else step.line)]
    return [(ask.instruction, ask.line) for ask in step.questions]


def _reads_with_lines(step: Step) -> list[tuple[str, int]]:
    """Every key `step` reads, from Read and then from its templates, each with its line."""
    interpolated = [
        (key, line) for text, line in _templates_of(step) for key in interpolated_paths(text)
    ]
    return [(key, step.reads_line) for key in step.reads] + interpolated


def _keys_produced_by_kind(procedure: Procedure, kind: KindName) -> set[str]:
    """The names of the keys produced by the steps of one kind."""
    return {field.name for step in procedure.steps if step.kind == kind for field in step.produces}


def _unproduced_read(
    procedure: Procedure,
    step: Step,
    key: str,
    stood: str,
    aggregate_keys: set[str],
    decision_keys: set[str],
) -> str:
    """What is wrong with a read no step produces: a field of an Aggregate, a Decide...

    `stood` says what the read `key` is; the message names it as written.
    """
    base, _, member = stood.partition(".")
    written = key.partition(".")[0]
    if member and base in aggregate_keys:
        aggregation, _, field = member.partition(".")
        if field and aggregation in _aggregation_names(procedure, base):
            return no_such_field(f"{written}.{aggregation}", "true_or_false", field)
        return f"unknown_field: {written} has no aggregation {aggregation}"
    if member and base in decision_keys:
        return _decision_read(procedure, written, member)
    answer_type = produced_types(procedure).get(base) if member else None
    if answer_type in ANSWER_TYPES:
        return no_such_field(written, answer_type, member)
    return f"unknown_key: {key} is read in {step.name} before any step produces it"


def _aggregation_names(procedure: Procedure, key: str) -> set[str]:
    """The names of the aggregations of the Aggregate steps that produce `key`."""
    return {
        each.name
        for step in procedure.steps
        if step.kind == "aggregate" and any(field.name == key for field in step.produces)
        for each in step.aggregations
    }


def _decision_read(procedure: Procedure, base: str, member: str) -> str:
    """What is wrong with a read `<decision>.<member>` that names no question."""
    question = member.partition(".")[0]
    asked = {
        ask.name: ask.type
        for other in procedure.steps
        if other.kind == "decide"
        for ask in other.questions
    }
    if question in asked and "." in member:
        return no_such_field(f"{base}.{question}", asked[question], member)
    return f"unknown_field: {base} has no question {question}"


def _for_only_keys(procedure: Procedure) -> set[str]:
    """Keys that only the body of a For produces: no path out of the loop carries them."""
    inside = {name for loop in procedure.loops if loop.form == "for" for name in loop.steps}
    produced_inside: set[str] = set()
    produced_outside: set[str] = set()
    for step in procedure.steps:
        (produced_inside if step.name in inside else produced_outside).update(produced_names(step))
    return produced_inside - produced_outside


def _ends_pass(step: Step) -> bool:
    return step.continues or CONTINUE_TARGET in (target for _, target in step.branches)


def _pass_ends(procedure: Procedure, loop: Loop, available: dict[str, set[str]]) -> list[set[str]]:
    """The keys held at each point where a pass of `loop` can end.

    A pass ends at a Continue of a direct step, and where a loop directly inside exits to
    Continue.
    """
    body = (procedure.step(name) for name in loop.steps)
    ends = [
        available[step.name] | produced_names(step)
        for step in body
        if step.loop == loop.name and _ends_pass(step)
    ]
    for inner in procedure.loops:
        if inner.exit == CONTINUE_TARGET and procedure.parent_loop(inner) == loop:
            ends += _exit_keys(procedure, inner, available)
    return ends


def _exit_keys(procedure: Procedure, loop: Loop, available: dict[str, set[str]]) -> list[set[str]]:
    """The keys held at each point where `loop` can be left.

    A For keeps nothing its passes wrote; a Loop keeps what the step that finished it had, and
    an Until may also end at its head.
    """
    if loop.form == "for":
        return [available[loop.steps[0]] | ({loop.into} if loop.into else set())]
    ends = _pass_ends(procedure, loop, available)
    if loop.form != "until":
        return ends
    body = (procedure.step(name) for name in loop.steps)
    answered = [
        available[step.name] | produced_names(step)
        for step in body
        if any(field.name == loop.until_key for field in step.produces)
    ]
    return [*ends, *answered, available[loop.name]]


def validate_collect(procedure: Procedure) -> None:
    """Refuse a Collect whose key some pass of the body ends without."""
    if not procedure.steps:
        return
    available = guaranteed_keys(procedure)
    for loop in (loop for loop in procedure.loops if loop.form == "for" and loop.collect):
        refuse_header(
            loop, collect_problem(procedure, loop, _pass_ends(procedure, loop, available))
        )


def validate_reads_available(procedure: Procedure) -> None:
    """Refuse a read of a key that some path to the step leaves unwritten."""
    if not procedure.steps:
        return
    available = guaranteed_keys(procedure)
    for_only = _for_only_keys(procedure)
    for step in procedure.steps:
        for key, line in _reads_with_lines(step):
            if step.kind == "end" and key not in for_only and not is_loop_path(procedure, key):
                continue
            _refuse_unavailable_read(procedure, step, key, line, available[step.name])


def _refuse_unavailable_read(
    procedure: Procedure, step: Step, key: str, line: int, guaranteed: set[str]
) -> None:
    """Refuse the read `key` of `step`, given the keys every path to the step carries."""
    # What starts with an item is there in the body, whatever field it goes on to name.
    if key.partition(".")[0] in _items_at(procedure, step):
        return
    reachable = (
        guaranteed | _loop_keys(procedure, step) | loop_keys_behind(procedure, step, guaranteed)
    )
    if key in reachable or _answer_field_base(key) in reachable:
        return
    # `unavailable` has nothing to say about a key that is not a loop path.
    why = unavailable(procedure, step, key)
    why = why or f"{key} is read in {step.name} but not every path to it produces it"
    raise diagnostic(line, f"unavailable_key: {why}")


def required_end_keys(procedure: Procedure) -> tuple[str, ...]:
    """The keys End reads that every path to it produces, in the order End reads them."""
    end = next((step for step in procedure.steps if step.kind == "end"), None)
    if end is None:
        return ()
    available = guaranteed_keys(procedure)[end.name]
    return tuple(key for key in end.reads if key in available)


def validate_reserved_keys(procedure: Procedure) -> None:
    """Refuse a name the runtime keeps for itself, or a value named like a loop."""
    problem = name_problem(procedure)
    if problem is not None:
        raise ProcedureError(problem)
