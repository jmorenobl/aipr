"""What the loop keys hold at one point of a run."""

from collections.abc import Mapping, Sequence

from aipr.model import JsonObject, LoopPass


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
