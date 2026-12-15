"""The key every loop has, written by the runtime: what may be read of it and what it holds."""

from collections.abc import Mapping, Sequence

from aipr.model import JsonObject, LoopPass, Procedure, Step


def body_keys(procedure: Procedure, step: Step) -> set[str]:
    """The loop keys `step` reads as the body of a loop: the loop whole, its pass, bare `index`."""
    around = [loop.name for loop in procedure.loops if step.name in loop.steps]
    keys = {key for name in around for key in (name, f"{name}.index")}
    return keys | {"index"} if around else keys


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
