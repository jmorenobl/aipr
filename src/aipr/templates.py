"""What a hole in a template is, and the only code that fills one (pure, no I/O)."""

import json
import re
from collections.abc import Mapping

from aipr.model import JsonObject, JsonValue
from aipr.paths import resolve_path

_IDENTIFIER = r"[a-z][a-z0-9_]*"
_HOLE = re.compile(
    rf"\{{(?:assets\[(?P<asset>[^\]]+)\]|(?P<path>{_IDENTIFIER}(?:\.{_IDENTIFIER})*))\}}"
)
"""`{<path>}` or `{assets[<name>]}`; any other brace is just a brace."""


def interpolated_paths(text: str) -> tuple[str, ...]:
    """The state paths a template reads, in the order written."""
    return tuple(hole["path"] for hole in _HOLE.finditer(text) if hole["path"])


def as_text(value: JsonValue) -> str:
    """A string as it is; any other value as JSON."""
    return value if isinstance(value, str) else json.dumps(value)


def fill_paths(text: str, state: JsonObject, assets: Mapping[str, str] | None = None) -> str:
    """The text with its holes filled in one pass, so nothing inserted is read again.

    A hole the state or the assets cannot fill stays as written.
    """
    known_assets = assets or {}

    def filled(hole: re.Match[str]) -> str:
        if hole["asset"]:
            return known_assets.get(hole["asset"], hole[0])
        held, value = resolve_path(state, hole["path"])
        if not held:
            return hole[0]
        return as_text(value)

    return _HOLE.sub(filled, text)
