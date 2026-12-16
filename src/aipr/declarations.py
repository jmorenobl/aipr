"""What the names of a procedure stand for, from what it declares; pure, no I/O."""

from aipr.model import Loop, Procedure


def standing_for(procedure: Procedure, loop: Loop | None, path: str) -> str | None:
    """`path` with the item it starts with replaced by the key that item holds.

    The item is the one of `loop` or of a loop around it, and any other path is returned as it
    is. An item holds a known key only when For loops collect one key into its list: None for
    the item of any other list.
    """
    word, dot, rest = path.partition(".")
    while loop is not None and loop.item != word:
        loop = procedure.parent_loop(loop)
    if loop is None:
        return path
    collected = {each.collect for each in procedure.loops if each.into == loop.items}
    return f"{collected.pop()}{dot}{rest}" if len(collected) == 1 else None
