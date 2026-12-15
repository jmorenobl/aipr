"""Dotted read paths: `<key>`, `<key>.<field>`, `<decision>.<question>.<field>`…"""

from aipr.model import JsonObject, JsonValue


def last_word(path: str) -> str:
    """The name a read reaches its step under: the last word of its path."""
    return path.rpartition(".")[2]


def resolve_path(state: JsonObject, path: str) -> tuple[bool, JsonValue]:
    """Whether the state holds the path, and the value it names when it does."""
    current: JsonValue = state
    for word in path.split("."):
        if not isinstance(current, dict) or word not in current:
            return False, None
        current = current[word]
    return True, current
