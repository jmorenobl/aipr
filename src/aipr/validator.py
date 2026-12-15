"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

import re
from collections.abc import Iterator
from pathlib import PurePosixPath, PureWindowsPath
from typing import NoReturn

from aipr import loop_keys
from aipr.errors import ProcedureError
from aipr.loop_keys import (
    body_keys,
    exit_marks,
    exited_keys,
    is_loop_path,
    keys_behind,
    name_problem,
    unavailable,
    unknown_field,
)
from aipr.model import (
    ANSWER_TYPES,
    CONTINUE_TARGET,
    LABELED_TYPES,
    Config,
    Field,
    Loop,
    Procedure,
    Question,
    Step,
)
from aipr.paths import last_word

_INTERPOLATED = re.compile(r"\{([A-Za-z_][\w.]*)\}")


def _enter(procedure: Procedure, name: str) -> str:
    """The step the flow reaches when it goes to `name`: a Loop is entered at its first step."""
    loop = procedure.find_loop(name)
    return loop.steps[0] if loop else name


def _successors(procedure: Procedure, step: Step) -> set[str]:
    targets = list(step.targets)
    loop = procedure.find_loop(step.loop)
    if (step.continues or CONTINUE_TARGET in targets) and loop:
        targets += [loop.steps[0], *procedure.exit_targets(loop)]
    return {_enter(procedure, name) for name in targets if name}


def _loop_keys(procedure: Procedure, step: Step) -> set[str]:
    """What the body of a loop lets `step` read: the loop keys and the Over item."""
    items = {loop.item for loop in procedure.loops if loop.item and step.name in loop.steps}
    return items | body_keys(procedure, step)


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


def _keys_before(procedure: Procedure, target: Step) -> set[str]:
    """Keys produced by the steps that can run before `target`."""
    seen = _steps_before(procedure, target)
    return set[str]().union(
        *(_produced_names(step) for step in procedure.steps if step.name in seen)
    )


def _validate_item_producers(procedure: Procedure) -> None:
    """The Over item belongs to its loop: no step may produce a key with its name."""
    for loop in (loop for loop in procedure.loops if loop.item):
        for step in procedure.steps:
            for field in step.produces:
                if field.name != loop.item:
                    continue
                line = field.line if step.name in loop.steps else loop.line
                raise ProcedureError(
                    f"procedure.aip:{line}: error duplicate_producer: {field.name} "
                    f"is produced in {step.name} and is the item of Loop {loop.name}"
                )


def validate_duplicate_producers(procedure: Procedure) -> None:
    """Refuse a step that produces a key an earlier step on its path already produced."""
    _validate_item_producers(procedure)
    _validate_into_producers(procedure)
    for step in procedure.steps:
        earlier = _earlier_steps_on_path(procedure, step)
        for field in step.produces:
            for other in earlier:
                if any(f.name == field.name for f in other.produces):
                    raise ProcedureError(
                        f"procedure.aip:{field.line}: error duplicate_producer: {field.name} "
                        f"is produced in {step.name} and already in {other.name}"
                    )


def _earlier_steps_on_path(procedure: Procedure, step: Step) -> list[Step]:
    """Steps that run before `step`: within its own pass if it is in a loop, else on any path."""
    before = _steps_before(procedure, step, pass_only=bool(step.loop))
    mine = _loop_names_around(procedure, step)
    return [
        other
        for other in procedure.steps
        if other.name in before
        and other.name != step.name
        and (not mine or mine <= _loop_names_around(procedure, other))
    ]


def _loop_names_around(procedure: Procedure, step: Step) -> set[str]:
    """Names of every loop whose body holds `step`, nested ones included."""
    return {loop.name for loop in _enclosing_loops(procedure, step.loop)}


def _pass_successors(procedure: Procedure, step: Step) -> set[str]:
    """Where `step` leads without going back to a loop head."""
    targets = [name for name in step.targets if name]
    loop = procedure.find_loop(step.loop)
    if (
        (step.continues or CONTINUE_TARGET in step.targets)
        and loop
        and loop.exit != CONTINUE_TARGET
    ):
        targets.append(loop.exit)
    return {_enter(procedure, name) for name in targets}


def _steps_before(procedure: Procedure, target: Step, pass_only: bool = False) -> set[str]:
    """Steps that can run before `target`; `pass_only` ignores the edges back to a loop head."""
    predecessors: dict[str, set[str]] = {step.name: set() for step in procedure.steps}
    for step in procedure.steps:
        reached = _pass_successors(procedure, step) if pass_only else _successors(procedure, step)
        for name in reached & predecessors.keys():
            predecessors[name].add(step.name)
    seen: set[str] = set()
    pending = [target.name]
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
            raise ProcedureError(
                f"procedure.aip:{line}: error duplicate_step: {name} is defined more than once"
            )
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
            raise ProcedureError(
                f"procedure.aip:{loop.exit_line}: error flow_leaves_body: Loop {loop.name} "
                f"exits to {loop.exit}, which is outside Loop {parent.name}"
            )


def validate_loop_flow(procedure: Procedure) -> None:
    """Refuse a body step whose Next_Step or branch goes to a step outside its loop."""
    bodies = _loop_bodies(procedure)
    _validate_loop_exits(procedure, bodies)
    for step in procedure.steps:
        if not step.loop:
            continue
        for target in step.targets:
            if target != CONTINUE_TARGET and target not in bodies[step.loop]:
                raise ProcedureError(
                    f"procedure.aip:{step.next_line}: error flow_leaves_body: {step.name} "
                    f"goes to {target}, which is outside Loop {step.loop}"
                )


def validate_loop_entry(procedure: Procedure) -> None:
    """Refuse a step outside a loop that jumps into its body past the first step."""
    for step in procedure.steps:
        jumps = [(step.next_step, step.next_line)]
        jumps += [
            (target, line)
            for (_, target), line in zip(step.branches, step.branch_lines, strict=False)
        ]
        for target, line in jumps:
            for loop in procedure.loops:
                entered = loop.steps if procedure.parent_loop(loop) else loop.steps[1:]
                if step.name not in loop.steps and target in entered:
                    raise ProcedureError(
                        f"procedure.aip:{line}: error jump_into_body: {step.name} "
                        f"goes to {target}, which is inside Loop {loop.name}"
                    )


def _jumps(step: Step) -> list[tuple[str, int]]:
    jumps = [(step.next_step, step.next_line)] if step.next_step else []
    jumps += [
        (target, line) for (_, target), line in zip(step.branches, step.branch_lines, strict=False)
    ]
    if step.confidence_target:
        jumps.append((step.confidence_target, step.confidence_line))
    return jumps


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
                edges[step.name] = _jumps(step)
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
            raise ProcedureError(
                f"procedure.aip:{line}: error cycle_without_loop: {name} "
                f"goes back to {target} and there is no Loop"
            )
        _walk(edges, target, path, done)
    path.pop()
    done.add(name)


def validate_reachable(procedure: Procedure) -> None:
    """Refuse a step that no path from the first step reaches."""
    if not procedure.steps:
        return
    by_name = {step.name: step for step in procedure.steps}
    seen = {procedure.steps[0].name}
    pending = [procedure.steps[0]]
    while pending:
        for name in _successors(procedure, pending.pop()):
            if name in by_name and name not in seen:
                seen.add(name)
                pending.append(by_name[name])
    for step in procedure.steps:
        if step.name not in seen:
            raise ProcedureError(
                f"procedure.aip: error unreachable_step: {step.name} is not reached by any step"
            )


def validate_reads(procedure: Procedure) -> None:
    """Refuse a step that reads a key no earlier step produces."""
    into_keys = _into_keys(procedure)
    aggregate_keys = _keys_produced_by_kind(procedure, "aggregate")
    decision_keys = _keys_produced_by_kind(procedure, "decide")
    available = _guaranteed_keys(procedure) if procedure.steps else {}
    for step in procedure.steps:
        known = _keys_before(procedure, step) | _loop_keys(procedure, step) | into_keys
        _refuse_ambiguous_reads(step)
        _refuse_unknown_loop_fields(procedure, step, _behind(procedure, step, available[step.name]))
        for key in step.reads:
            _refuse_field_of_plain_key(procedure, step, key)
            if not {key, _answer_field_base(key)} & known and not is_loop_path(procedure, key):
                raise _unproduced_read_error(procedure, step, key, aggregate_keys, decision_keys)
        for key, line in _interpolated_keys(step):
            if key not in known and not is_loop_path(procedure, key):
                raise ProcedureError(
                    f"procedure.aip:{line}: error unknown_key: {key} "
                    f"is read in {step.name} before any step produces it"
                )


def _behind(procedure: Procedure, step: Step, guaranteed: set[str]) -> set[str]:
    """The loop keys of the exits `step` may count on, given what every path to it carries."""
    behind = keys_behind(procedure, guaranteed)
    return behind | _end_keys(procedure, step) if step.kind == "end" else behind


def _refuse_unknown_loop_fields(procedure: Procedure, step: Step, behind: set[str]) -> None:
    """Refuse a read, from Read or from a question, of a field a loop key does not have."""
    for key, line in _reads_with_lines(step):
        problem = unknown_field(procedure, step, key, behind)
        if problem:
            raise ProcedureError(f"procedure.aip:{line}: error unknown_field: {problem}")


def _refuse_field_of_plain_key(procedure: Procedure, step: Step, key: str) -> None:
    """Refuse `<key>.<field>` when the key is a plain value, not an answer."""
    base, _, field = key.partition(".")
    if not field:
        return
    kind = _produced_types(procedure).get(base)
    if kind is None or kind in ANSWER_TYPES:
        return
    article = "an" if kind in ("integer", "object") else "a"
    raise ProcedureError(
        f"procedure.aip:{step.reads_line}: error unknown_field: "
        f"{base} is {article} {kind} and has no field {field}"
    )


def _refuse_ambiguous_reads(step: Step) -> None:
    """Refuse two different reads of one step that reach it under the same last word."""
    first_by_word: dict[str, str] = {}
    for key in step.reads:
        word = last_word(key)
        earlier = first_by_word.setdefault(word, key)
        if earlier != key:
            raise ProcedureError(
                f"procedure.aip:{step.reads_line}: error ambiguous_read: "
                f"{earlier} and {key} both reach {step.name} as {word}"
            )


def _answer_field_base(key: str) -> str:
    """The key an answer's `<key>.value` or `<key>.confidence` read belongs to, else the read."""
    base, _, field = key.rpartition(".")
    return base if field in ("value", "confidence") and base else key


def _interpolated_keys(step: Step) -> list[tuple[str, int]]:
    """The keys a Decide question interpolates, each with the line of its question."""
    return [
        (key, ask.line) for ask in step.questions for key in _INTERPOLATED.findall(ask.instruction)
    ]


def _reads_with_lines(step: Step) -> list[tuple[str, int]]:
    """Every key `step` reads, from Read and then from its questions, each with its line."""
    return [(key, step.reads_line) for key in step.reads] + _interpolated_keys(step)


def _into_keys(procedure: Procedure) -> set[str]:
    """The names of the Into lists of the loops."""
    return {loop.into for loop in procedure.loops if loop.into}


def _keys_produced_by_kind(procedure: Procedure, kind: str) -> set[str]:
    """The names of the keys produced by the steps of one kind."""
    return {field.name for step in procedure.steps if step.kind == kind for field in step.produces}


def _unproduced_read_error(
    procedure: Procedure, step: Step, key: str, aggregate_keys: set[str], decision_keys: set[str]
) -> ProcedureError:
    """The error for a read no step produces: unknown_field for an Aggregate's or Decide's."""
    base, _, member = key.partition(".")
    if member and base in aggregate_keys:
        return ProcedureError(
            f"procedure.aip:{step.reads_line}: error unknown_field: "
            f"{base} has no aggregation {member}"
        )
    if member and base in decision_keys:
        return _decision_read_error(procedure, step, base, member)
    answer_type = _produced_types(procedure).get(base) if member else None
    if answer_type in ANSWER_TYPES:
        return ProcedureError(
            f"procedure.aip:{step.reads_line}: error unknown_field: "
            f"{base} is a {answer_type} answer; its fields are value and confidence"
        )
    return ProcedureError(
        f"procedure.aip:{step.reads_line}: error unknown_key: {key} "
        f"is read in {step.name} before any step produces it"
    )


def _decision_read_error(
    procedure: Procedure, step: Step, base: str, member: str
) -> ProcedureError:
    """The unknown_field error for a read `<decision>.<member>` that names no question."""
    question = member.partition(".")[0]
    asked = {
        ask.name: ask.type
        for other in procedure.steps
        if other.kind == "decide"
        for ask in other.questions
    }
    prefix = f"procedure.aip:{step.reads_line}: error unknown_field: "
    if question in asked and "." in member:
        return ProcedureError(
            f"{prefix}{base}.{question} is a {asked[question]} answer; "
            "its fields are value and confidence"
        )
    return ProcedureError(f"{prefix}{base} has no question {question}")


def _produced_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each key a step other than an Aggregate or a Decide produces."""
    return {
        field.name: field.type
        for step in procedure.steps
        if step.kind not in ("aggregate", "decide")
        for field in step.produces
    }


def _flow_edges(procedure: Procedure) -> list[tuple[str, str]]:
    """Every transition, including the points where a Loop Until may end the loop."""
    edges = [
        (step.name, target) for step in procedure.steps for target in _successors(procedure, step)
    ]
    by_name = {step.name: step for step in procedure.steps}
    for loop in procedure.loops:
        edges.extend(
            (name, _enter(procedure, target))
            for name in loop.steps
            for target in procedure.exit_targets(loop)
            if loop.form == "until"
            and any(field.name == loop.until_key for field in by_name[name].produces)
        )
    return edges


def _predecessors(procedure: Procedure) -> dict[str, list[str]]:
    """For each step, the steps that flow into it."""
    incoming: dict[str, list[str]] = {step.name: [] for step in procedure.steps}
    for source, target in _flow_edges(procedure):
        incoming.get(target, []).append(source)
    return incoming


def _edge_keys(
    procedure: Procedure,
    available: dict[str, set[str]],
    made: dict[str, set[str]],
    source: str,
    target: str,
) -> set[str] | None:
    """The keys and exit marks an edge carries, None for no edge.

    A For pass leaves only the Into list behind.
    """
    enclosing = _enclosing_loops(procedure, procedure.step(source).loop)
    for loop in (loop for loop in reversed(enclosing) if loop.form == "for"):
        if target in loop.steps[1:]:
            continue
        if target == loop.steps[0]:
            return None
        left = exit_marks(_enclosing_loops(procedure, loop.name), target)
        return available[loop.steps[0]] | left | ({loop.into} if loop.into else set())
    return available[source] | made[source] | exit_marks(enclosing, target)


def _enclosing_loops(procedure: Procedure, name: str) -> list[Loop]:
    """The loops around the loop `name`, itself included, innermost first."""
    chain: list[Loop] = []
    loop = procedure.find_loop(name)
    while loop is not None:
        chain.append(loop)
        loop = procedure.parent_loop(loop)
    return chain


def _guaranteed_keys(procedure: Procedure) -> dict[str, set[str]]:
    """Keys written, and loops exited, on every path to each step (fixpoint over the flow)."""
    incoming = _predecessors(procedure)
    made = {step.name: _produced_names(step) for step in procedure.steps}
    every = set().union(*made.values())
    every |= _into_keys(procedure)
    every |= exit_marks(procedure.loops, "")
    available = {name: set(every) for name in incoming}
    available[procedure.steps[0].name] = set()
    changed = True
    while changed:
        changed = False
        for name, sources in list(incoming.items())[1:]:
            value = _meet(procedure, available, made, name, sources)
            if value is not None and value != available[name]:
                available[name] = value
                changed = True
    return available


def _meet(
    procedure: Procedure,
    available: dict[str, set[str]],
    made: dict[str, set[str]],
    name: str,
    sources: list[str],
) -> set[str] | None:
    """The keys every edge into `name` carries; None when no edge carries any."""
    carried = [
        keys
        for source in sources
        if (keys := _edge_keys(procedure, available, made, source, name)) is not None
    ]
    return set.intersection(*carried) if carried else None


def _for_only_keys(procedure: Procedure) -> set[str]:
    """Keys that only the body of a For produces: no path out of the loop carries them."""
    inside = {name for loop in procedure.loops if loop.form == "for" for name in loop.steps}
    produced_inside: set[str] = set()
    produced_outside: set[str] = set()
    for step in procedure.steps:
        (produced_inside if step.name in inside else produced_outside).update(_produced_names(step))
    return produced_inside - produced_outside


def _produced_names(step: Step) -> set[str]:
    """The keys a step writes, plus `<key>.<aggregation>` for each aggregation it computes."""
    names = {field.name for field in step.produces}
    names |= {f"{field.name}.{agg.name}" for field in step.produces for agg in step.aggregations}
    return names | {f"{field.name}.{ask.name}" for field in step.produces for ask in step.questions}


def _ends_pass(step: Step) -> bool:
    return step.continues or CONTINUE_TARGET in (target for _, target in step.branches)


def _check_collect(procedure: Procedure, loop: Loop, available: dict[str, set[str]]) -> None:
    body = [procedure.step(name) for name in loop.steps]
    if not any(loop.collect in _produced_names(step) for step in body):
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error unknown_key: {loop.collect} "
            f"is collected by For {loop.name} but no step of its body produces it"
        )
    for step in (step for step in body if step.loop == loop.name):
        written = available[step.name] | _produced_names(step)
        if _ends_pass(step) and loop.collect not in written:
            raise ProcedureError(
                f"procedure.aip:{loop.line}: error unavailable_key: {loop.collect} "
                f"is collected by For {loop.name} but not every pass produces it"
            )


def validate_collect(procedure: Procedure) -> None:
    """Refuse a Collect whose key the body does not produce on every path to a Continue."""
    if not procedure.steps:
        return
    available = _guaranteed_keys(procedure)
    for loop in (loop for loop in procedure.loops if loop.form == "for" and loop.collect):
        _check_collect(procedure, loop, available)


def _validate_into_producers(procedure: Procedure) -> None:
    """The Into list is produced at the For header: nothing else may produce it."""
    for loop in (loop for loop in procedure.loops if loop.form == "for" and loop.into):
        if loop.into == loop.item:
            raise ProcedureError(
                f"procedure.aip:{loop.line}: error duplicate_producer: {loop.into} "
                f"is the item and the Into list of For {loop.name}"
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
            raise ProcedureError(
                f"procedure.aip:{line}: error duplicate_producer: {field.name} "
                f"is produced in {step.name} and is the Into list of For {loop.name}"
            )


def validate_reads_available(procedure: Procedure) -> None:
    """Refuse a read of a key that some path to the step leaves unwritten."""
    if not procedure.steps:
        return
    available = _guaranteed_keys(procedure)
    for_only = _for_only_keys(procedure)
    for step in procedure.steps:
        reachable = available[step.name] | _loop_keys(procedure, step)
        reachable |= _behind(procedure, step, available[step.name])
        for key, line in _reads_with_lines(step):
            if step.kind == "end" and key not in for_only and not is_loop_path(procedure, key):
                continue
            if key not in reachable and _answer_field_base(key) not in reachable:
                # `unavailable` has nothing to say about a key that is not a loop path.
                why = unavailable(procedure, step, key)
                why = why or f"{key} is read in {step.name} but not every path to it produces it"
                raise ProcedureError(f"procedure.aip:{line}: error unavailable_key: {why}")


def required_end_keys(procedure: Procedure) -> tuple[str, ...]:
    """The keys End reads that every path to it produces, in the order End reads them."""
    end = next((step for step in procedure.steps if step.kind == "end"), None)
    if end is None:
        return ()
    available = _guaranteed_keys(procedure)[end.name]
    return tuple(key for key in end.reads if key in available)


RESERVED_KEYS = loop_keys.RESERVED_KEYS


def validate_reserved_keys(procedure: Procedure) -> None:
    """Refuse a name the runtime keeps for itself, or a value named like a loop."""
    problem = name_problem(procedure)
    if problem:
        raise ProcedureError(problem)


def _check_over_list(loop: Loop, types_by_key: dict[str, set[str]]) -> None:
    if loop.items not in types_by_key:
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error unknown_key: {loop.items} "
            f"is the list of Loop {loop.name} but nothing produces it"
        )
    if "list" not in types_by_key[loop.items]:
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error type_mismatch: {loop.items} "
            f"is the list of Loop {loop.name} but it is not a list"
        )


def _refuse_until_on_loop_key(procedure: Procedure, loop: Loop) -> NoReturn:
    """A loop key is a plain value, once it is readable where the Until looks at it."""
    body = [procedure.step(name) for name in loop.steps]
    # A step of a nested loop would see the keys of a loop that is not running at this Until.
    point = next((step for step in body if step.loop == loop.name), body[0])
    behind = _behind(procedure, point, _guaranteed_keys(procedure)[point.name])
    problem = unknown_field(procedure, point, loop.until, behind)
    if problem:
        raise ProcedureError(f"procedure.aip:{loop.line}: error unknown_field: {problem}")
    if loop.until not in behind | body_keys(procedure, point):
        why = unavailable(procedure, point, loop.until)
        raise ProcedureError(f"procedure.aip:{loop.line}: error unavailable_key: {why}")
    raise _plain_until_error(loop)


def _plain_until_error(loop: Loop) -> ProcedureError:
    return ProcedureError(
        f"procedure.aip:{loop.line}: error condition_on_plain_value: {loop.until} "
        f"is the Until of Loop {loop.name} but it is a plain value"
    )


def _check_until_key(procedure: Procedure, loop: Loop, types_by_key: dict[str, set[str]]) -> None:
    """Refuse an Until whose key is not produced or does not fit the way it is tested."""
    if loop.until_key not in types_by_key:
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error unknown_key: {loop.until} "
            f"is the Until of Loop {loop.name} but no step produces it"
        )
    if loop.until_aggregation:
        _check_until_aggregation(loop, procedure)
        _check_until_decision_choice(loop, procedure)
        return
    if not types_by_key[loop.until] & set(ANSWER_TYPES):
        raise _plain_until_error(loop)
    labeled = types_by_key[loop.until] & set(LABELED_TYPES)
    if labeled and not loop.until_operator:
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error comparison_required: {loop.until} "
            f"is a {sorted(labeled)[0]}, so the Until of Loop {loop.name} "
            "must compare it with == or !="
        )


def _check_until_aggregation(loop: Loop, procedure: Procedure) -> None:
    """Refuse an Until on an aggregation the Aggregate producing the key does not have."""
    producers = [step for step in procedure.steps if loop.until_key in _produced_names(step)]
    names = {aggregation.name for step in producers for aggregation in step.aggregations}
    questions = {ask.name for step in producers for ask in step.questions}
    fields, noun = (names, "aggregation") if names else (questions, "question")
    if fields and loop.until_aggregation not in fields:
        raise ProcedureError(
            f"procedure.aip:{loop.line}: error unknown_field: "
            f"{loop.until_key} has no {noun} {loop.until_aggregation}"
        )


def validate_loop_until(procedure: Procedure) -> None:
    """Refuse a loop whose Until key no step of the procedure produces."""
    types_by_key: dict[str, set[str]] = {}
    for step in procedure.steps:
        for field in step.produces:
            types_by_key.setdefault(field.name, set()).add(field.type)
    for over in (loop for loop in procedure.loops if loop.form in ("over", "for")):
        _check_over_list(over, types_by_key)
    for loop in (loop for loop in procedure.loops if loop.form == "until"):
        if is_loop_path(procedure, loop.until):
            _refuse_until_on_loop_key(procedure, loop)
        _check_until_key(procedure, loop, types_by_key)


def _check_until_decision_choice(loop: Loop, procedure: Procedure) -> None:
    """Refuse an Until on a choice question of a Decide that does not compare it."""
    if loop.until_operator or loop.until not in _labeled_decision_answers(procedure):
        return
    raise ProcedureError(
        f"procedure.aip:{loop.line}: error comparison_required: "
        f"{loop.until} is a {_decision_answer_type(procedure, loop.until)}, so the Until of "
        f"Loop {loop.name} must compare it with == or !="
    )


def _choice_labels(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    return {
        field.name: field.labels
        for step in procedure.steps
        for field in step.produces
        if field.type in LABELED_TYPES
    }


def _decision_labels(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    """The labels of each `<decision>.<question>` answer."""
    return {
        f"{field.name}.{ask.name}": ask.answer_labels
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
        for ask in step.questions
    }


def validate_branches(procedure: Procedure) -> None:
    """Refuse a Route that leaves a label of the choice it reads without a branch."""
    labels = _choice_labels(procedure)
    labels.update(dict.fromkeys(_aggregation_sources(procedure), ("true", "false")))
    decision_labels = _decision_labels(procedure)
    labels.update(decision_labels)
    for step in (step for step in procedure.steps if step.kind == "route"):
        covered = {label for label, _ in step.branches}
        for key in step.reads:
            missing = [label for label in labels.get(key, ()) if label not in covered]
            if missing:
                raise ProcedureError(
                    f"procedure.aip:{step.reads_line}: error missing_branch: {step.name} "
                    f"has no branch for {', '.join(missing)} of {key}"
                )
        _check_decision_branch_labels(step, decision_labels)


def _check_decision_branch_labels(step: Step, decision_labels: dict[str, tuple[str, ...]]) -> None:
    """Refuse a branch for a value the Decide answer it reads cannot take."""
    for key in step.reads:
        if key not in decision_labels:
            continue
        for (label, _), line in zip(step.branches, step.branch_lines, strict=False):
            if label not in decision_labels[key]:
                raise ProcedureError(
                    f"procedure.aip:{line}: error unknown_label: {label} "
                    f"is not a label of {key} ({', '.join(decision_labels[key])})"
                )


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


def _barred_sources(procedure: Procedure) -> list[tuple[int, str]]:
    """The (line, source) of every aggregation and Until that carries a probability bar."""
    barred = [
        (aggregation.line, aggregation.source)
        for step in procedure.steps
        if step.kind == "aggregate"
        for aggregation in step.aggregations
        if aggregation.bar is not None
    ]
    barred += [
        (loop.line, loop.until)
        for loop in procedure.loops
        if loop.form == "until" and loop.until_bar
    ]
    return barred


def validate_aggregation_bars(procedure: Procedure) -> None:
    """Refuse a probability bar on an answer that an agent produced: it carries no probability."""
    unbarrable = _answers_without_confidence(procedure)
    whole = _whole_aggregate_culprits(procedure)
    for line, source in _barred_sources(procedure):
        culprit = whole.get(source, source)
        for keys, code, description in unbarrable:
            if culprit in keys:
                raise ProcedureError(
                    f"procedure.aip:{line}: error {code}: "
                    f"{culprit} is {description} and has no probability to bar"
                )


def validate_confidence_checks(procedure: Procedure) -> None:
    """Refuse a Confidence_Below on an answer that carries no confidence."""
    unchecked = _answers_without_confidence(procedure)
    for step in (s for s in procedure.steps if s.confidence_below is not None):
        for key in step.reads:
            for keys, code, description in unchecked:
                if key in keys:
                    raise ProcedureError(
                        f"procedure.aip:{step.confidence_line}: error {code}: "
                        f"{key} is {description} and has no confidence to check"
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


def validate_choice_comparisons(procedure: Procedure) -> None:
    """Refuse an aggregation over a labeled answer that does not say which label it compares."""
    labeled_keys = _labeled_keys(procedure)
    answers = _labeled_decision_answers(procedure)
    for step in procedure.steps:
        for aggregation in step.aggregations:
            if aggregation.operator:
                continue
            culprit, kind = _labeled_culprit(aggregation.source, labeled_keys, answers)
            if culprit:
                raise ProcedureError(
                    f"procedure.aip:{aggregation.line}: error comparison_required: "
                    f"{culprit} is a {kind} and needs == or != with a label"
                )


def _answer_label_maps(procedure: Procedure) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """The labels of every choice answer, and the names of every true_or_false answer."""
    labels = _choice_labels(procedure)
    boolean_keys = _keys_produced_as(procedure, "true_or_false")
    boolean_keys |= {
        f"{field.name}.{aggregation.name}"
        for step in procedure.steps
        if step.kind == "aggregate"
        for field in step.produces
        for aggregation in step.aggregations
    }
    for answer, answer_labels in _decision_labels(procedure).items():
        if answer_labels == ("true", "false"):
            boolean_keys.add(answer)
        else:
            labels[answer] = answer_labels
    return labels, boolean_keys


def _label_mismatch(
    source: str,
    value: str,
    labels: dict[str, tuple[str, ...]],
    boolean_keys: set[str],
) -> str:
    """Why comparing `source` with `value` is wrong, or an empty string when it is fine."""
    if source in labels and value not in labels[source]:
        return f"{value} is not a label of {source} ({', '.join(labels[source])})"
    if source in boolean_keys and value not in ("true", "false"):
        return f"{source} is true_or_false and compares with true or false, not {value}"
    return ""


def _answers_by_decision(procedure: Procedure) -> dict[str, list[str]]:
    """The `<decision>.<question>` names of each key a decision produces."""
    return {
        field.name: [f"{field.name}.{ask.name}" for ask in step.questions]
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
    }


def _label_comparisons(procedure: Procedure) -> Iterator[tuple[int, str, str]]:
    """Every (line, answer, compared value) of an aggregation or Until that compares."""
    decisions = _answers_by_decision(procedure)
    for step in procedure.steps:
        for aggregation in step.aggregations:
            if aggregation.operator:
                for source in decisions.get(aggregation.source, [aggregation.source]):
                    yield aggregation.line, source, aggregation.value
    for loop in procedure.loops:
        if loop.form == "until" and loop.until_operator:
            yield loop.line, loop.until, loop.until_value


def validate_comparison_labels(procedure: Procedure) -> None:
    """Refuse a comparison with a label the choice lacks, or a true_or_false with a non-boolean."""
    labels, boolean_keys = _answer_label_maps(procedure)
    for line, source, value in _label_comparisons(procedure):
        problem = _label_mismatch(source, value, labels, boolean_keys)
        if problem:
            raise ProcedureError(f"procedure.aip:{line}: error unknown_label: {problem}")


def validate_unique_aggregations(procedure: Procedure) -> None:
    """Refuse an Aggregate step that names two aggregations alike."""
    for step in procedure.steps:
        seen: set[str] = set()
        for aggregation in step.aggregations:
            if aggregation.name in seen:
                raise ProcedureError(
                    f"procedure.aip:{aggregation.line}: error duplicate_aggregation: "
                    f"the aggregation {aggregation.name} is already named in {step.name}"
                )
            seen.add(aggregation.name)


def validate_aggregations_present(procedure: Procedure) -> None:
    """Refuse an Aggregate step without an Aggregations block or without a Produce key."""
    for step in procedure.steps:
        if step.kind not in ("aggregate", "decide"):
            continue
        label = "Aggregate" if step.kind == "aggregate" else "Decide"
        if step.kind == "aggregate" and not step.aggregations:
            raise ProcedureError(
                f"procedure.aip:{step.line}: error missing_clause: "
                f"Aggregate {step.name} has no aggregations"
            )
        if step.kind == "decide" and not step.questions:
            raise ProcedureError(
                f"procedure.aip:{step.line}: error missing_clause: "
                f"Decide {step.name} asks no question"
            )
        if not step.produces:
            raise ProcedureError(
                f"procedure.aip:{step.line}: error missing_clause: {label} {step.name} names no key"
            )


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
                raise ProcedureError(
                    f"procedure.aip:{question.line}: error question_labels: "
                    f"{question.name}: {problem}"
                )
            if question.name in seen:
                raise ProcedureError(
                    f"procedure.aip:{question.line}: error duplicate_question: {question.name}"
                )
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
            raise ProcedureError(
                f"procedure.aip:{field.line}: error question_labels: {field.name}: {problem}"
            )


def _check_criteria_labels(question: Question) -> None:
    """Refuse a criterion written for a label the question does not have."""
    for (label, _text), line in zip(question.criteria, question.criteria_lines, strict=False):
        if label not in question.answer_labels:
            raise ProcedureError(f"procedure.aip:{line}: error unknown_label: {label}")


def validate_aggregation_sources_read(procedure: Procedure) -> None:
    """Refuse an aggregation whose source key the Aggregate step does not Read."""
    for step in procedure.steps:
        for aggregation in step.aggregations:
            key = aggregation.source.split(".", 1)[0]
            if key not in step.reads:
                raise ProcedureError(
                    f"procedure.aip:{aggregation.line}: error source_not_read: "
                    f"the source {aggregation.source} is not in Read"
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


def _questions_by_key(procedure: Procedure) -> dict[str, set[str]]:
    """The question names of each key a decision produces, also under a For's Into list."""
    questions = {
        field.name: {ask.name for ask in step.questions}
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
    }
    for loop in procedure.loops:
        if loop.into and loop.collect in questions:
            questions[loop.into] = questions[loop.collect]
    return questions


def validate_aggregation_decision_questions(procedure: Procedure) -> None:
    """Refuse an aggregation over a question its decision does not have."""
    questions = _questions_by_key(procedure)
    for step in procedure.steps:
        for aggregation in step.aggregations:
            base, _, member = aggregation.source.partition(".")
            if member and base in questions and member not in questions[base]:
                raise ProcedureError(
                    f"procedure.aip:{aggregation.line}: error unknown_field: "
                    f"{base} has no question {member}"
                )


def validate_aggregation_plain_sources(procedure: Procedure) -> None:
    """Refuse an aggregation over a value that is not an answer."""
    plain = _plain_keys(procedure)
    for step in procedure.steps:
        for aggregation in step.aggregations:
            if aggregation.source in plain:
                raise ProcedureError(
                    f"procedure.aip:{aggregation.line}: error condition_on_plain_value: "
                    f"{aggregation.source} is not an answer and cannot be aggregated"
                )


def validate_route_plain_reads(procedure: Procedure) -> None:
    """Refuse a Route that reads a whole aggregation key instead of one aggregation."""
    plain = {
        field.name
        for step in procedure.steps
        if step.kind in ("aggregate", "decide")
        for field in step.produces
    }
    for step in procedure.steps:
        if step.kind != "route":
            continue
        for key in step.reads:
            if key in plain | body_keys(procedure, step) | exited_keys(procedure.loops):
                raise ProcedureError(
                    f"procedure.aip:{step.reads_line}: error condition_on_plain_value: "
                    f"{key} is not an answer and a Route cannot branch on it"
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


def validate_safe_paths(procedure: Procedure) -> None:
    """Refuse a script, prompt or Use path that is absolute or climbs out with '..'."""
    for step in procedure.steps:
        for path in (step.script, step.prompt_file, *step.uses):
            if path and _is_unsafe(path):
                raise ProcedureError(
                    f"procedure.aip: error unsafe_path: {path} in {step.name} "
                    "must be relative to the procedure folder"
                )


def validate_requires_declared(procedure: Procedure) -> None:
    """Refuse a procedure that runs a script but declares no Requires in its header."""
    first = next((step for step in procedure.steps if step.kind == "script"), None)
    if first is None or procedure.requires:
        return
    raise ProcedureError(
        f"procedure.aip:{first.line}: error missing_requires: Execute {first.name} runs a "
        "script, but the header declares no Requires; add Requires <interpreter> <version>, "
        "such as Requires python 3.10"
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
