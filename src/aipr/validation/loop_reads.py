"""Whether the run has what a loop header reads when it looks at it; pure, no I/O.

Each problem is "<code>: <message>", or empty when there is none.
"""

from aipr.model import ANSWER_TYPES, LIST_TYPES, Loop, Procedure
from aipr.validation.declarations import no_such_field, standing_for
from aipr.validation.loop_keys import is_loop_path
from aipr.validation.routes import answer_values

ANSWER_FIELDS = ("value", "confidence")


def answer_field_base(name: str) -> str:
    """The key an answer's `<key>.value` or `<key>.confidence` belongs to, else empty."""
    base, _, field = name.rpartition(".")
    return base if field in ANSWER_FIELDS else ""


def outer_items(procedure: Procedure, loop: Loop) -> set[str]:
    """The items of the loops around `loop`: the pass that reaches it holds them."""
    items: set[str] = set()
    outer = procedure.parent_loop(loop)
    while outer is not None:
        items.add(outer.item)
        outer = procedure.parent_loop(outer)
    return items - {""}


def _list_type_problem(procedure: Procedure, key: str) -> str:
    """The code and complaint about a key that is no list to go over, else empty."""
    # A loop key is a number or an object of the runtime's, whether or not it is readable here.
    if is_loop_path(procedure, key):
        return "type_mismatch: it is not a list"
    if any(each.into == key for each in procedure.loops):
        return ""
    types = {field.type for step in procedure.steps for field in step.produces if field.name == key}
    if not types:
        return "unknown_key: nothing produces it"
    return "" if types & LIST_TYPES else "type_mismatch: it is not a list"


def _list_key_problem(procedure: Procedure, loop: Loop) -> str:
    return _list_type_problem(procedure, loop.items)


def _item_type_problem(procedure: Procedure, loop: Loop) -> str:
    """The complaint about an outer item that holds no list; an unknown one is left to the run."""
    key = standing_for(procedure, procedure.parent_loop(loop), loop.items)
    if key is None:
        return ""
    problem = _list_type_problem(procedure, key)
    # A collected key that nothing produces is the Collect's to report.
    return problem if problem.startswith("type_mismatch") else ""


def over_problem(procedure: Procedure, loop: Loop, head_keys: set[str]) -> str:
    """Why an Over or a For may find no list to go over.

    `head_keys` holds the keys every path to the loop carries. The item of an outer loop is
    there in every pass, and has the type of the key it holds.
    """
    outer = loop.items in outer_items(procedure, loop)
    find = _item_type_problem if outer else _list_key_problem
    problem = find(procedure, loop)
    subject = f"{loop.items} is the list of {loop.word} {loop.name}"
    if problem:
        code, _, complaint = problem.partition(": ")
        return f"{code}: {subject} but {complaint}"
    if outer or loop.items in head_keys:
        return ""
    return f"unavailable_key: {subject} but not every path to the loop produces it"


def plain_until_problem(loop: Loop) -> str:
    return (
        f"condition_on_plain_value: {loop.until} "
        f"is the Until of Loop {loop.name} but it is a plain value"
    )


def until_field_problem(loop: Loop, watched: Loop, kind: str) -> str:
    """Why an Until on a field of a key declared as `kind` is on no one answer: it always is.

    `watched` is `loop` on the name its Until stands for.
    """
    field = watched.until_aggregation
    if kind in LIST_TYPES or (kind in ANSWER_TYPES and field in ANSWER_FIELDS):
        return plain_until_problem(loop)
    return no_such_field(loop.until_key, kind, field)


def watched_by_until(procedure: Procedure, loop: Loop) -> str:
    """The name an Until asks about: an item it starts with is the key that item holds.

    Empty for an item that holds no known key.
    """
    return standing_for(procedure, procedure.parent_loop(loop), loop.until) or ""


def _is_answer_field(procedure: Procedure, name: str) -> bool:
    return answer_field_base(name) in answer_values(procedure)


def until_value_problem(procedure: Procedure, loop: Loop) -> str:
    """Why an Until names something that is never an answer, whatever produced it.

    A For's Into list has no declared type to look at, nor does an item that holds no known key.
    """
    watched = watched_by_until(procedure, loop)
    lists = {each.into for each in procedure.loops}
    plain = not watched or watched.partition(".")[0] in lists
    on_item = loop.until_key in outer_items(procedure, loop)
    if plain or (on_item and _is_answer_field(procedure, watched)):
        return plain_until_problem(loop)
    return ""


def _inner_fors(procedure: Procedure, loop: Loop) -> list[Loop]:
    """The For loops anywhere inside the body of `loop`."""
    return [
        inner for inner in procedure.loops if inner.form == "for" and procedure.holds(loop, inner)
    ]


def collect_problem(procedure: Procedure, loop: Loop, pass_ends: list[set[str]]) -> str:
    """Why a For may find nothing to collect from a pass.

    `pass_ends` holds the keys carried at each point where a pass ends.
    """
    produced = {
        field.name for step in procedure.steps if step.name in loop.steps for field in step.produces
    }
    subject = f"{loop.collect} is collected by For {loop.name}"
    if loop.collect not in produced | {inner.into for inner in _inner_fors(procedure, loop)}:
        return f"unknown_key: {subject} but no step of its body produces it"
    if all(loop.collect in keys for keys in pass_ends):
        return ""
    return f"unavailable_key: {subject} but not every pass produces it"


def _pass_keys(procedure: Procedure, loop: Loop) -> set[str]:
    """The keys the body of `loop` writes that are still there when the pass is over.

    What a pass of a nested For writes is lost when that For exits.
    """
    lost = {name for inner in _inner_fors(procedure, loop) for name in inner.steps}
    return {
        field.name
        for step in procedure.steps
        if step.name in loop.steps and step.name not in lost
        for field in step.produces
    }


def until_problem(procedure: Procedure, loop: Loop, head_keys: set[str]) -> str:
    """Why an Until may find no answer to look at.

    `head_keys` holds the keys every path to the loop carries.
    """
    if loop.until_key in head_keys | _pass_keys(procedure, loop):
        return ""
    return (
        f"unavailable_key: {loop.until} is the Until of Loop {loop.name} "
        "but neither every path to the loop nor a pass of its body produces it"
    )
