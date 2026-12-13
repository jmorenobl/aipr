"""Writing procedure folders to disk."""

import tempfile
from collections.abc import Mapping
from pathlib import Path

from aipr.errors import AiprError
from aipr.loader import load_folder


def write_files(folder: Path, files: Mapping[str, str]) -> None:
    """Write each relative path of `files` under `folder`."""
    for relative, content in files.items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def validate_in_temp_dir(files: Mapping[str, str]) -> str | None:
    """Write `files` to a temporary folder and return the diagnostics, or None when valid."""
    with tempfile.TemporaryDirectory() as temp:
        write_files(Path(temp), files)
        try:
            load_folder(Path(temp))
        except AiprError as error:
            return str(error)
    return None
