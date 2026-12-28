"""Procedure folders written to disk, and a made folder read in a directory of its own."""

import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path

from aipr.errors import AiprError
from aipr.model import JsonObject

FolderReader = Callable[[Path], JsonObject]
"""Reads and checks a folder, and gives its graph; raises AiprError when it is not valid."""


def write_files(folder: Path, files: Mapping[str, str]) -> None:
    """Write each relative path of `files` under `folder`."""
    for relative, content in files.items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _reason(error: Exception, folder: Path) -> str:
    """Why a write failed, without the path of the folder it was written in."""
    text = error.strerror if isinstance(error, OSError) and error.strerror else str(error)
    return text.replace(str(folder), "").strip()


def unwritable_reason(files: Mapping[str, str]) -> str | None:
    """The first of `files` that cannot be written after the others, and why; None when all can."""
    with tempfile.TemporaryDirectory() as temp:
        for path, content in files.items():
            try:
                write_files(Path(temp), {path: content})
            except (OSError, ValueError, TypeError) as error:
                return f"{path}: {_reason(error, Path(temp))}"
    return None


def read_in_temp_dir(files: Mapping[str, str], read: FolderReader) -> JsonObject | str:
    """The graph of `files` written to a temporary folder, or the diagnostics when not valid."""
    with tempfile.TemporaryDirectory() as temp:
        try:
            write_files(Path(temp), files)
        except (OSError, ValueError) as error:
            return f"the files cannot be written: {error}"
        try:
            return read(Path(temp))
        except AiprError as error:
            return str(error)
