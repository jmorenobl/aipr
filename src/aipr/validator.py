"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import replace
from functools import partial
from pathlib import PurePosixPath, PureWindowsPath
from typing import NoReturn

from aipr.availability import (
    enclosing_loops,
    enter,
    guaranteed_keys,
    into_keys,
    produced_names,
)
from aipr.declarations import (
    declaration_problems,
    no_such_field,
    standing_for,
    typed_read_problems,
)
from aipr.errors import ProcedureError, diagnostic
from aipr.loop_keys import (
    body_keys,
    exited_keys,
    is_loop_path,
    keys_behind,
    name_problem,
    unavailable,
    unknown_field,
)
from aipr.loop_reads import (
    ANSWER_FIELDS,
    collect_problem,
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
    CONTINUE_TARGET,
    KIND_NAMES,
    LABELED_TYPES,
    LIST_TYPES,
    Aggregation,
    Config,
    Field,
    Loop,
    Procedure,
    Question,
    Step,
)
from aipr.paths import last_word
from aipr.routes import answer_values
from aipr.templates import interpolated_paths


def _successors(procedure: Procedure, step: Step) -> set[str]:
    targets = list(step.targets)
    loop = procedure.find_loop(step.loop)
    if step.ends_pass and loop:
        targets += [loop.steps[0], *procedure.exit_targets(loop)]
    return {enter(procedure, name) for name in targets if name}


def _items_at(procedure: Procedure, step: Step) -> set[str]:
    """The items of the loops whose body holds `step`."""
    return {loop.item for loop in procedure.loops if loop.item and step.name in loop.steps}


def _loop_keys(procedure: Procedure, step: Step) -> set[str]:
    """What the body of a loop lets `step` read: the loop keys and the Over item."""
    return _items_at(procedure, step) | body_keys(procedure, step)


def _end_keys(procedure: Procedure, end: Step) -> set[str]:
    """The exit keys End may read even if only some paths leave their loop."""
    return exited_keys(
        [loop for loop in procedure.loops if not _hidden_by_for(procedure, loop, end)]
    )


def _hidden_by_for(procedure: Procedure, loop: Loop, step: Step) -> bool:
    """A For pass leaves nothing behind, so the loops inside it have no iterations outside it."""
    parent = procedure.parent_loop(loop)
    while parent is not None:
        if parent.form == "for" and step.name not in parent.steps:
            return True
        parent = procedure.parent_loop(parent)
    return False


def _outlives(procedure: Procedure, writer: str, holder: str) -> bool:
    """Whether a write made in the body of `writer` is still there in the body of `holder`.

    A For around the write that is not also around `holder` has dropped it by then.
    """
    around_holder = enclosing_loops(procedure, holder)
    return all(
        loop in around_holder for loop in enclosing_loops(procedure, writer) if loop.form == "for"
    )


def _may_be_there_at(procedure: Procedure, writer: str, holder: str, loop: Loop) -> bool:
    """Whether what `writer` leaves in the body of `holder` may be there when `loop` starts.

    It lasts as long as a pass of the innermost For around `holder`, so `loop` must be inside
    that For and be reached before the pass ends.
    """
    owner = next((each for each in enclosing_loops(procedure, holder) if each.form == "for"), None)
    if owner and not procedure.holds(owner, loop):
        return False
    successors = partial(_run_successors, within=owner.name if owner else "")
    return writer in _steps_before(procedure, procedure.step(loop.steps[0]), successors)


def _body_writes_of_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """A step of the body that produces the item, or a For nested in it that collects into it."""
    for name in loop.steps:
        for field in procedure.step(name).produces:
            if field.name == loop.item:
                yield field.line, f"{loop.item} is produced in {name}"
    for inner in procedure.loops:
        if inner.into == loop.item and procedure.holds(loop, inner):
            yield inner.line, f"{loop.item} is the Into list of For {inner.name}"


def _earlier_writes_of_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """A step outside the body whose write of the item may be there when the loop starts."""
    for step in procedure.steps:
        if step.name in loop.steps or all(field.name != loop.item for field in step.produces):
            continue
        if _may_be_there_at(procedure, step.name, step.loop, loop):
            yield loop.line, f"{loop.item} is produced in {step.name}"


def _earlier_lists_named_as_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """Another For, apart from this loop, that may have left its Into list under the item."""
    for other in procedure.loops:
        nested = other == loop or procedure.holds(loop, other) or procedure.holds(other, loop)
        if nested or other.into != loop.item:
            continue
        if _may_be_there_at(procedure, other.steps[0], other.parent, loop):
            yield loop.line, f"{loop.item} is the Into list of For {other.name}"


def _outer_items_named_as_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    for outer in enclosing_loops(procedure, loop.parent):
        if outer.item == loop.item:
            yield loop.line, f"{loop.item} is the item of {outer.word} {outer.name}"


_ITEM_CLASHES = (
    _body_writes_of_item,
    _earlier_writes_of_item,
    _earlier_lists_named_as_item,
    _outer_items_named_as_item,
)


def _validate_item_producers(procedure: Procedure) -> None:
    """The item of a loop needs a free name: not held at the loop, nor written by its body."""
    for loop in (loop for loop in procedure.loops if loop.item):
        clashes = (clash for find in _ITEM_CLASHES for clash in find(procedure, loop))
        line, cause = next(clashes, (0, ""))
        if cause:
            raise diagnostic(
                line, f"duplicate_producer: {cause} and is the item of {loop.word} {loop.name}"
            )


def _repeated_in_a_step[Named: (Field, Aggregation)](
    procedure: Procedure, named_in: Callable[[Step], tuple[Named, ...]]
) -> Iterator[tuple[Step, Named]]:
    """Every entry of a step that takes the name of an earlier entry of that step."""
    for step in procedure.steps:
        seen: set[str] = set()
        for entry in named_in(step):
            if entry.name in seen:
                yield step, entry
            seen.add(entry.name)


def _refuse_repeated_keys(procedure: Procedure) -> None:
    """Refuse a step that produces one name twice, at the second."""
    for step, field in _repeated_in_a_step(procedure, lambda step: step.produces):
        raise diagnostic(
            field.name_line, f"duplicate_producer: {field.name} is produced twice in {step.name}"
        )


def validate_duplicate_producers(procedure: Procedure) -> None:
    """Refuse a key produced twice in one step, or again on the path of an earlier producer."""
    _refuse_repeated_keys(procedure)
    _validate_item_producers(procedure)
    _validate_into_producers(procedure)
    graphs = {
        False: _predecessors(procedure, _successors),
        True: _predecessors(procedure, _pass_successors),
    }
    around = {step.name: _loop_names_around(procedure, step) for step in procedure.steps}
    for step in procedure.steps:
        earlier = _earlier_steps_on_path(procedure, step, graphs[bool(step.loop)], around)
        for field in step.produces:
            for other in earlier:
                if any(f.name == field.name for f in other.produces):
                    raise diagnostic(
                        field.line,
                        f"duplicate_producer: {field.name} "
                        f"is produced in {step.name} and already in {other.name}",
                    )


def _earlier_steps_on_path(
    procedure: Procedure,
    step: Step,
    predecessors: Mapping[str, set[str]],
    around: Mapping[str, set[str]],
) -> list[Step]:
    """Steps that run before `step`: within its own pass if it is in a loop, else on any path.

    `predecessors` follows pass edges for a step in a loop, every edge otherwise; `around` maps
    each step to the loops that hold it. Only steps whose writes are still there at `step`.
    """
    before = _walk_back(predecessors, step.name)
    mine = around[step.name]
    return [
        other
        for other in procedure.steps
        if other.name in before
        and other.name != step.name
        and (not mine or mine <= around[other.name])
        and _outlives(procedure, other.loop, step.loop)
    ]


def _loop_names_around(procedure: Procedure, step: Step) -> set[str]:
    """Names of every loop whose body holds `step`, nested ones included."""
    return {loop.name for loop in enclosing_loops(procedure, step.loop)}


def _pass_successors(procedure: Procedure, step: Step) -> set[str]:
    """Where `step` leads without going back to a loop head."""
    targets = [name for name in step.targets if name]
    loop = procedure.find_loop(step.loop)
    if step.ends_pass and loop and loop.exit != CONTINUE_TARGET:
        targets.append(loop.exit)
    return {enter(procedure, name) for name in targets}


def _run_successors(procedure: Procedure, step: Step, within: str) -> set[str]:
    """Where `step` leads, counting what a later pass sees: a Loop goes back, a For does not.

    The end of a pass of the loop named `within`, if any, leads nowhere.
    """
    targets = [name for name in step.targets if name != CONTINUE_TARGET]
    if step.ends_pass:
        targets += _after_pass(procedure, procedure.find_loop(step.loop), within)
    return {enter(procedure, name) for name in targets}


def _after_pass(procedure: Procedure, loop: Loop | None, within: str) -> list[str]:
    """Where the end of a pass of `loop` may lead, without the next pass of a For."""
    if loop is None or loop.name == within:
        return []
    again = [] if loop.form == "for" else [loop.steps[0]]
    if loop.exit != CONTINUE_TARGET:
        return [*again, loop.exit]
    return again + _after_pass(procedure, procedure.parent_loop(loop), within)


def _steps_before(
    procedure: Procedure, target: Step, successors: Callable[[Procedure, Step], set[str]]
) -> set[str]:
    """Steps that can run before `target`, following the edges `successors` gives."""
    return _walk_back(_predecessors(procedure, successors), target.name)


def _predecessors(
    procedure: Procedure, successors: Callable[[Procedure, Step], set[str]]
) -> dict[str, set[str]]:
    """For each step, the steps that lead straight to it along the edges `successors` gives."""
    predecessors: dict[str, set[str]] = {step.name: set() for step in procedure.steps}
    for step in procedure.steps:
        for name in successors(procedure, step) & predecessors.keys():
            predecessors[name].add(step.name)
    return predecessors


def _walk_back(predecessors: Mapping[str, set[str]], target: str) -> set[str]:
    """Every step that can run before `target` in the `predecessors` graph."""
    seen: set[str] = set()
    pending = [target]
    while pending:
        for name in predecessors[pending.pop()] - seen:
            seen.add(name)
            pending.append(name)
    return seen


def validate_unique_names(procedure: Procedure) -> None:
    """Refuse two steps or loops that share a name; they share one namespace."""
    named = [(step.line, step.name) for step in procedure.steps]
    named += [(loop.line, loop.name) for loop in procedure.loops]
    seen: set[str] = set()
    for line, name in sorted(named, key=lambda item: item[0]):
        if name in seen:
            raise diagnostic(line, f"duplicate_step: {name} is defined more than once")
        seen.add(name)


def _loop_bodies(procedure: Procedure) -> dict[str, set[str]]:
    """For each loop, the names a flow inside it may go to: its steps and its nested loops."""
    bodies = {loop.name: set(loop.steps) for loop in procedure.loops}
    for inner in procedure.loops:
        parent = procedure.parent_loop(inner)
        if parent:
            bodies[parent.name].add(inner.name)
    return bodies


def _validate_loop_exits(procedure: Procedure, bodies: dict[str, set[str]]) -> None:
    """Refuse a nested loop whose exit line goes outside the loop that contains it."""
    for loop in procedure.loops:
        parent = procedure.parent_loop(loop)
        if parent and loop.exit != CONTINUE_TARGET and loop.exit not in bodies[parent.name]:
            raise diagnostic(
                loop.exit_line,
                f"flow_leaves_body: {loop.word} {loop.name} "
                f"exits to {loop.exit}, which is outside {parent.word} {parent.name}",
            )


def validate_loop_flow(procedure: Procedure) -> None:
    """Refuse a jump of a body step, or a nested loop's exit, that leaves the enclosing body."""
    bodies = _loop_bodies(procedure)
    _validate_loop_exits(procedure, bodies)
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        if loop is None:
            continue
        for target, line in step.jumps:
            if target != CONTINUE_TARGET and target not in bodies[loop.name]:
                raise diagnostic(
                    line,
                    f"flow_leaves_body: {step.name} "
                    f"goes to {target}, which is outside {loop.word} {loop.name}",
                )


def validate_loop_entry(procedure: Procedure) -> None:
    """Refuse a jump or a loop exit into a body from outside: a body is entered by its loop's name.

    The first such line of the file is reported.
    """
    loop_of = {step.name: step.loop for step in procedure.steps}
    problems: list[tuple[int, str]] = []
    for subject, around, target, line in _transfers(procedure):
        loop = procedure.find_loop(loop_of.get(target, ""))
        if loop and loop.name not in around:
            problems.append(
                (line, f"{subject} to {target}, which is inside {loop.word} {loop.name}")
            )
    if problems:
        line, problem = min(problems)
        raise diagnostic(line, f"jump_into_body: {problem}")


def _transfers(procedure: Procedure) -> Iterator[tuple[str, set[str], str, int]]:
    """Every jump and loop exit: (subject, loops around the source, target, line)."""
    for step in procedure.steps:
        around = _loop_names_around(procedure, step)
        for target, line in step.jumps:
            yield f"{step.name} goes", around, target, line
    for loop in procedure.loops:
        around = {outer.name for outer in enclosing_loops(procedure, loop.name)} - {loop.name}
        yield f"{loop.word} {loop.name} exits", around, loop.exit, loop.exit_line


def validate_no_cycle_without_loop(procedure: Procedure) -> None:
    """Refuse a flow that, within one body, goes back to a node that already led to it."""
    scopes = [""] + [loop.name for loop in procedure.loops]
    for scope in scopes:
        edges: dict[str, list[tuple[str, int]]] = {}
        for loop in procedure.loops:
            parent = procedure.parent_loop(loop)
            if (parent.name if parent else "") == scope:
                edges[loop.name] = [(loop.exit, loop.exit_line)]
        for step in procedure.steps:
            if (step.loop or "") == scope:
                edges[step.name] = list(step.jumps)
        done: set[str] = set()
        for first in edges:
            _walk(edges, first, [], done)


def _walk(
    edges: dict[str, list[tuple[str, int]]], name: str, path: list[str], done: set[str]
) -> None:
    """Depth-first walk that refuses the first edge leading back to a node on the path."""
    if name in done:
        return
    path.append(name)
    for target, line in edges[name]:
        if target not in edges:
            continue
        if target in path:
            raise diagnostic(
                line, f"cycle_without_loop: {name} goes back to {target} and there is no Loop"
            )
        _walk(edges, target, path, done)
    path.pop()
    done.add(name)


def validate_reachable(procedure: Procedure) -> None:
    """Refuse the first step of the file that no path from the first step reaches."""
    if not procedure.steps:
        return
    seen = _reached_steps(procedure)
    for step in procedure.steps:
        if step.name not in seen:
            line, subject = _unreached_subject(procedure, step, seen)
            problem = f"{subject} is not reached by any step"
            raise diagnostic(line, f"unreachable_step: {problem}")


def _reached_steps(procedure: Procedure) -> set[str]:
    by_name = {step.name: step for step in procedure.steps}
    seen = {procedure.steps[0].name}
    pending = [procedure.steps[0]]
    while pending:
        for name in _successors(procedure, pending.pop()):
            if name in by_name and name not in seen:
                seen.add(name)
                pending.append(by_name[name])
    return seen


def _unreached_subject(procedure: Procedure, step: Step, seen: set[str]) -> tuple[int, str]:
    """What to report for an unreached `step`: the outermost loop nothing enters, else the step."""
    unentered = [
        loop for loop in enclosing_loops(procedure, step.loop) if loop.steps[0] not in seen
    ]
    if unentered:
        return unentered[-1].line, f"{unentered[-1].word} {unentered[-1].name}"
    return step.line, step.name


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
        _refuse_unknown_loop_fields(procedure, step, _behind(procedure, step, available[step.name]))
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


def _behind(procedure: Procedure, step: Step, guaranteed: set[str]) -> set[str]:
    """The loop keys of the exits `step` may count on, given what every path to it carries."""
    behind = keys_behind(procedure, guaranteed)
    return behind | _end_keys(procedure, step) if step.kind == "end" else behind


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
    kind = "list" if base in into_keys(procedure) else _produced_types(procedure).get(base)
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
    base, _, field = key.rpartition(".")
    return base if field in ("value", "confidence") and base else key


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


def _keys_produced_by_kind(procedure: Procedure, kind: str) -> set[str]:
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
    if member:
        problem = _member_problem(
            procedure, key.partition(".")[0], base, member, aggregate_keys, decision_keys
        )
        if problem:
            return problem
    return f"unknown_key: {key} is read in {step.name} before any step produces it"


def _member_problem(
    procedure: Procedure,
    written: str,
    base: str,
    member: str,
    aggregate_keys: set[str],
    decision_keys: set[str],
) -> str:
    """What is wrong with a read `<base>.<member>` whose base has no such member, else empty."""
    # What a For collects into its list is a list: it has no fields to read.
    if base in into_keys(procedure):
        return no_such_field(written, "list", member)
    if base in aggregate_keys:
        aggregation, _, field = member.partition(".")
        if field and aggregation in _aggregation_names(procedure, base):
            return no_such_field(f"{written}.{aggregation}", "true_or_false", field)
        return f"unknown_field: {written} has no aggregation {aggregation}"
    if base in decision_keys:
        return _decision_read(procedure, written, member)
    answer_type = _produced_types(procedure).get(base)
    if answer_type in ANSWER_TYPES:
        return no_such_field(written, answer_type, member)
    return ""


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


def _produced_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each key a step other than an Aggregate or a Decide produces."""
    return {
        field.name: field.type
        for step in procedure.steps
        if step.kind not in ("aggregate", "decide")
        for field in step.produces
    }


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
        _refuse_header(
            loop, collect_problem(procedure, loop, _pass_ends(procedure, loop, available))
        )


def _validate_into_producers(procedure: Procedure) -> None:
    """The Into list is produced at the For header: nothing else may produce it."""
    for loop in (loop for loop in procedure.loops if loop.form == "for" and loop.into):
        if loop.into == loop.item:
            raise diagnostic(
                loop.line,
                f"duplicate_producer: {loop.into} is the item and the Into list of For {loop.name}",
            )
        _refuse_into_producer(procedure, loop)


def _refuse_into_producer(procedure: Procedure, loop: Loop) -> None:
    """A step that produces the Into list: on the header if it runs before the loop."""
    first = procedure.steps.index(procedure.step(loop.steps[0]))
    for index, step in enumerate(procedure.steps):
        for field in step.produces:
            if field.name != loop.into:
                continue
            before = index < first and not step.loop
            line = loop.line if before else field.line
            raise diagnostic(
                line,
                f"duplicate_producer: {field.name} "
                f"is produced in {step.name} and is the Into list of For {loop.name}",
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
    reachable = guaranteed | _loop_keys(procedure, step) | _behind(procedure, step, guaranteed)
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
    if problem:
        raise ProcedureError(problem)


def _head_keys(procedure: Procedure, loop: Loop) -> set[str]:
    """What every path to `loop` carries; nothing when its body is not among the steps."""
    return guaranteed_keys(procedure).get(loop.steps[0], set())


def _refuse_header(loop: Loop, problem: str) -> None:
    if problem:
        raise diagnostic(loop.line, f"{problem}")


def _refuse_until_on_loop_key(procedure: Procedure, loop: Loop) -> NoReturn:
    """A loop key is a plain value, once it is readable where the Until looks at it."""
    body = [procedure.step(name) for name in loop.steps]
    # A step of a nested loop would see the keys of a loop that is not running at this Until.
    point = next((step for step in body if step.loop == loop.name), body[0])
    behind = _behind(procedure, point, guaranteed_keys(procedure)[point.name])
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
        kind = _produced_types(procedure).get(watched.until_key)
        if kind is not None:
            _refuse_header(loop, until_field_problem(loop, watched, kind))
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
    _refuse_header(loop, until_value_problem(procedure, loop))
    watched = replace(loop, until=watched_by_until(procedure, loop))
    if loop.until_key not in outer_items(procedure, loop):
        _check_until_key(procedure, loop, watched, types_by_key)
        _refuse_header(loop, until_problem(procedure, loop, _head_keys(procedure, loop)))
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
            _refuse_header(loop, over_problem(procedure, loop, _head_keys(procedure, loop)))
        elif loop.form == "until":
            _check_until(procedure, loop, types_by_key)


def _check_until_decision_choice(loop: Loop, watched: Loop, procedure: Procedure) -> None:
    """Refuse an Until on a choice question of a Decide that does not compare it."""
    if loop.until_operator or watched.until not in _labeled_decision_answers(procedure):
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
    collected = {
        f"{loop.into}.{answer.partition('.')[2]}": answer_labels
        for loop in procedure.loops
        if loop.into
        for answer, answer_labels in direct.items()
        if answer.partition(".")[0] == loop.collect
    }
    return direct | collected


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
    keys |= {loop.into for loop in procedure.loops if loop.into and loop.collect in keys}
    return keys


def _aggregation_sources(procedure: Procedure) -> set[str]:
    return {
        f"{field.name}.{aggregation.name}"
        for step in procedure.steps
        if step.kind == "aggregate"
        for field in step.produces
        for aggregation in step.aggregations
    }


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
        (_aggregation_sources(procedure), "confidence_on_aggregate", "an aggregation"),
    )


def _barred_sources(procedure: Procedure) -> list[tuple[int, str, str]]:
    """Every aggregation and Until that carries a probability bar.

    Each is (line, the name it asks about, the name as written).
    """
    barred = [
        (
            aggregation.line,
            standing_for(procedure, procedure.find_loop(step.loop), aggregation.source) or "",
            aggregation.source,
        )
        for step in procedure.steps
        if step.kind == "aggregate"
        for aggregation in step.aggregations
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


def _labeled_decision_answers(procedure: Procedure) -> dict[str, str]:
    """The type of each `<decision>.<question>` labeled answer, also through For lists."""
    direct = [
        (field.name, ask.name, ask.type)
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
        for ask in step.questions
        if ask.type in LABELED_TYPES
    ]
    return {
        f"{key}.{name}": kind for key, name, kind in direct + _collected_answers(procedure, direct)
    }


def _collected_answers(
    procedure: Procedure, direct: list[tuple[str, str, str]]
) -> list[tuple[str, str, str]]:
    """The decision answers again under the Into list of each loop that collects them."""
    return [
        (loop.into, name, kind)
        for loop in procedure.loops
        if loop.into
        for key, name, kind in direct
        if key == loop.collect
    ]


def _decision_answer_type(procedure: Procedure, answer: str) -> str:
    return _labeled_decision_answers(procedure).get(answer, "choice")


def _labeled_keys(procedure: Procedure) -> dict[str, str]:
    """The labeled type of each key a step declares, also under a loop's Into list."""
    keys = {
        field.name: field.type
        for step in procedure.steps
        for field in step.produces
        if field.type in LABELED_TYPES
    }
    keys |= {
        loop.into: keys[loop.collect]
        for loop in procedure.loops
        if loop.into and loop.collect in keys
    }
    return keys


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
    """The culprit found under the key an item stands for, named again by the item as written."""
    item = source.partition(".")[0]
    return f"{item}{culprit.removeprefix(stood.partition('.')[0])}"


def validate_choice_comparisons(procedure: Procedure) -> None:
    """Refuse an aggregation over a labeled answer that does not say which label it compares."""
    labeled_keys = _labeled_keys(procedure)
    answers = _labeled_decision_answers(procedure)
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        for aggregation in step.aggregations:
            stood = standing_for(procedure, loop, aggregation.source)
            if aggregation.operator or stood is None:
                continue
            culprit, kind = _labeled_culprit(stood, labeled_keys, answers)
            if culprit and stood != aggregation.source:
                culprit = _as_written(aggregation.source, stood, culprit)
            if culprit:
                raise diagnostic(
                    aggregation.line,
                    f"comparison_required: {culprit} is a {kind} and needs == or != with a label",
                )


def _answer_label_maps(procedure: Procedure) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """The labels of every choice answer, and the names of every true_or_false answer."""
    labels = _choice_labels(procedure)
    boolean_keys = _keys_produced_as(procedure, "true_or_false")
    boolean_keys |= _aggregation_sources(procedure)
    for answer, answer_labels in _decision_labels(procedure).items():
        if answer_labels == ("true", "false"):
            boolean_keys.add(answer)
        else:
            labels[answer] = answer_labels
    for loop in procedure.loops:
        if loop.into and loop.collect in labels:
            labels[loop.into] = labels[loop.collect]
        if loop.into and loop.collect in boolean_keys:
            boolean_keys.add(loop.into)
    return labels, boolean_keys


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
    """The `<decision>.<question>` names of each key a decision produces."""
    return {
        field.name: [f"{field.name}.{ask.name}" for ask in step.questions]
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
    }


def _label_comparisons(procedure: Procedure) -> Iterator[tuple[int, str, str, str]]:
    """Every aggregation or Until that compares.

    Each is (line, the answer it asks about, the answer as written, compared value).
    """
    decisions = _answers_by_decision(procedure)
    for step in procedure.steps:
        for aggregation in step.aggregations:
            stood = standing_for(procedure, procedure.find_loop(step.loop), aggregation.source)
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
    for step, aggregation in _repeated_in_a_step(procedure, lambda step: step.aggregations):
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
    collected = {loop.into for loop in procedure.loops if loop.into and loop.collect in plain}
    return plain | collected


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
    for loop in procedure.loops:
        if loop.into and members.get(loop.collect, ("",))[0] == "question":
            members[loop.into] = members[loop.collect]
    return members


def _key_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each other key, also a For's Into list when it collects an answer."""
    produced = _produced_types(procedure)
    collected = {
        loop.into: produced[loop.collect]
        for loop in procedure.loops
        if loop.into and produced.get(loop.collect) in ANSWER_TYPES
    }
    return produced | collected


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
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        for aggregation in step.aggregations:
            written = aggregation.source
            stood = standing_for(procedure, loop, written) or written
            if problem := _source_path_problem(stood, written, members, key_types):
                raise diagnostic(aggregation.line, problem)


def _is_inside_answer(answers: Iterable[str], source: str) -> bool:
    """Whether `source` goes past an answer into its value or confidence, as in ok.value."""
    base, _, field = source.rpartition(".")
    return field in ANSWER_FIELDS and base in answers


def _answers_through_lists(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    """The answers a For collects, named through its Into list.

    A decision's questions come as `<list>.<question>`; a collected answer key is the list itself.
    """
    answers = answer_values(procedure)
    through_lists = {
        f"{loop.into}.{name}": values
        for loop in procedure.loops
        if loop.into
        for name, values in _answers_under(answers, loop.collect)
    }
    collected = {
        loop.into: answers[loop.collect]
        for loop in procedure.loops
        if loop.into and loop.collect in answers
    }
    return through_lists | collected


def _answers_under(
    answers: dict[str, tuple[str, ...]], key: str
) -> Iterator[tuple[str, tuple[str, ...]]]:
    """The answers `<key>.<question>` of a key, each with the question alone as its name."""
    prefix = f"{key}."
    for name, values in answers.items():
        if name.startswith(prefix):
            yield name.removeprefix(prefix), values


def validate_aggregation_plain_sources(procedure: Procedure) -> None:
    """Refuse an aggregation over a value that is not an answer, or over a field of one."""
    plain = _plain_keys(procedure)
    answers = answer_values(procedure) | _answers_through_lists(procedure)
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        for aggregation in step.aggregations:
            stood = standing_for(procedure, loop, aggregation.source)
            if (
                stood is None
                or aggregation.source.partition(".")[0] in plain
                or is_loop_path(procedure, aggregation.source)
                or _is_inside_answer(answers, aggregation.source)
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
                raise ProcedureError(
                    f"aipr.toml: error unsafe_path: {check} in {name} "
                    "must be relative to the procedure folder"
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
            raise ProcedureError(f"error unknown_step: aipr.toml: {name} is not a Task_Agent step")
