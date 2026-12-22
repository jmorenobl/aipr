"""The key every loop has, written by the runtime: what may be read of it and what it holds."""

from collections.abc import Iterator, Mapping, Sequence

from aipr.errors import Diagnostic, line_diagnostic
from aipr.model import JsonObject, Loop, LoopPass, Procedure, Step

RESERVED_KEYS = frozenset({"index", "iterations"})


def _declared_names(procedure: Procedure) -> Iterator[tuple[int, str, str]]:
    """Every (line, name, what it is) a procedure gives to a loop or to a value."""
    for step in procedure.steps:
        for field in step.produces:
            yield field.line, field.name, f"is produced in {step.name}"
    for loop in procedure.loops:
        yield loop.line, loop.name, "is the name of a loop"
        if loop.item:
            yield loop.line, loop.item, f"is the item of {loop.word} {loop.name}"
        if loop.into:
            yield loop.line, loop.into, f"is the Into list of For {loop.name}"


def name_problem(procedure: Procedure) -> Diagnostic | None:
    """The diagnostic for the first name that the runtime or a loop already holds, if any."""
    loops = {loop.name for loop in procedure.loops}
    for line, name, role in sorted(_declared_names(procedure), key=lambda each: each[0]):
        if name in RESERVED_KEYS:
            return line_diagnostic(line, f"reserved_key: {name} {role} but the runtime keeps it")
        # Two loops of one name are a duplicate_step, told apart before this.
        if name in loops and role != "is the name of a loop":
            return line_diagnostic(
                line, f"duplicate_name: {name} {role} but it is the name of a loop"
            )
    return None


def body_keys(procedure: Procedure, step: Step) -> set[str]:
    """The loop keys `step` reads as the body of a loop: the loop whole, its pass, bare `index`."""
    around = [loop.name for loop in procedure.loops if step.name in loop.steps]
    keys = {key for name in around for key in (name, f"{name}.index")}
    return keys | {"index"} if around else keys


def unknown_field(procedure: Procedure, step: Step, path: str, behind: set[str]) -> str:
    """Why `path`, read in `step`, names no field of a loop key; empty when it may.

    `behind` holds the loop keys of the loops that have exited when `step` runs.
    """
    name, _, field = path.partition(".")
    loop = procedure.find_loop(name)
    if loop is None:
        return ""
    running = step.name in loop.steps
    if not running and f"{name}.iterations" not in behind:
        return ""
    only, where = ("index", "inside its body") if running else ("iterations", "after it exits")
    if field in ("", only):
        return ""
    return f"{path}: {name} is the key of {loop.word} {name}, which has only {only} {where}"


_BARE_UNAVAILABLE = {
    "index": "which is in no loop body",
    "iterations": "but no loop has exited on every path to it",
}


def is_loop_path(procedure: Procedure, path: str) -> bool:
    """Whether `path` reads a loop key: bare `index` or `iterations`, or a loop by its name."""
    return path in _BARE_UNAVAILABLE or procedure.find_loop(path.partition(".")[0]) is not None


def unavailable(procedure: Procedure, step: Step, path: str) -> str:
    """Why the loop path `path` has no value when `step` runs."""
    bare = _BARE_UNAVAILABLE.get(path)
    if bare:
        return f"{path} is read in {step.name}, {bare}"
    loop = procedure.find_loop(path.partition(".")[0])
    if loop is None:
        return ""
    return (
        f"{path} is read in {step.name}, where {loop.word} {loop.name} "
        "is neither running nor behind on every path"
    )


_SOME_EXIT = "exited some loop"


def _exit_mark(loop: str) -> str:
    # The space keeps a mark apart from every key a procedure can spell.
    return f"exited {loop}"


def exit_marks(around: Sequence[Loop], target: str) -> set[str]:
    """What a flow to the step `target` leaves behind, out of the loops `around` its source."""
    marks = {_exit_mark(loop.name) for loop in around if target not in loop.steps}
    return marks | {_SOME_EXIT} if marks else marks


def exited_keys(loops: Sequence[Loop]) -> set[str]:
    """The loop keys readable once `loops` have exited."""
    keys = {key for loop in loops for key in (loop.name, f"{loop.name}.iterations")}
    return keys | {"iterations"} if keys else keys


def keys_behind(procedure: Procedure, marks: set[str]) -> set[str]:
    """The loop keys of the exits that `marks` records."""
    keys = exited_keys([loop for loop in procedure.loops if _exit_mark(loop.name) in marks])
    # Each path may have left a different loop, which is still enough for bare `iterations`.
    return keys | {"iterations"} if _SOME_EXIT in marks else keys


def loop_view(passes: Sequence[LoopPass], exited: Mapping[str, int]) -> JsonObject:
    """The loop keys at one point of a run.

    `passes` are the ones running, outermost first; `exited` the passes each loop left behind
    ran, in the order the loops exited.
    """
    view: JsonObject = {}
    for name, count in exited.items():
        view[name] = {"iterations": count}
        view["iterations"] = count
    for each in passes:
        view[each.loop] = {"index": each.number - 1}
        view["index"] = each.number - 1
    return view
