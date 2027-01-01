"""Reading a list of objects out of a run file."""

from collections.abc import Callable

from aipr.model import JsonObject, JsonValue


def read_objects[T](raw: JsonValue, read: Callable[[JsonObject], T | None]) -> tuple[T, ...] | None:
    """Each item of a list read by `read` (an item that is no object reads as an empty one).

    None if `raw` is not a list or `read` gives None for any item.
    """
    if not isinstance(raw, list):
        return None
    found: list[T] = []
    for each in raw:
        item = read(each if isinstance(each, dict) else {})
        if item is None:
            return None
        found.append(item)
    return tuple(found)
