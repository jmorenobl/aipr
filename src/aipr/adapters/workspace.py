"""Writing procedure folders to disk."""

import shutil
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from aipr.errors import AiprError, UsageError
from aipr.loading.loader import load_folder


def require_free_folder(folder: Path) -> None:
    """Refuse an output folder that is a file, sits under a file, is unreadable or is not empty."""
    try:
        occupied = any(folder.iterdir())
    except FileNotFoundError:
        return
    except NotADirectoryError:
        what = "is not a directory" if folder.is_file() else "is under a file"
        raise UsageError(f"{folder} already exists and {what}") from None
    except OSError as error:
        raise UsageError(f"cannot read {folder}: {error}") from error
    if occupied:
        raise UsageError(f"{folder} already exists and is not empty")


def write_files(folder: Path, files: Mapping[str, str]) -> None:
    """Write each relative path of `files` under `folder`."""
    for relative, content in files.items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


@contextmanager
def copy_procedure(folder: Path) -> Iterator[Path]:
    """A fresh copy of the procedure folder without aipr.toml, deleted when the block ends."""
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(temp) / folder.resolve().name
        shutil.copytree(
            folder, copy, ignore=lambda directory, names: _skipped(folder, directory, names)
        )
        yield copy


def _skipped(root: Path, directory: str, names: list[str]) -> set[str]:
    return {"aipr.toml"} & set(names) if Path(directory) == root else set()


def relative_files(folder: Path) -> list[str]:
    """The relative paths of the files under `folder`, sorted."""
    return sorted(
        path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
    )


def validate_in_temp_dir(files: Mapping[str, str]) -> str | None:
    """Write `files` to a temporary folder and return the diagnostics, or None when valid."""
    with tempfile.TemporaryDirectory() as temp:
        try:
            write_files(Path(temp), files)
        except (OSError, ValueError) as error:
            return f"the files cannot be written: {error}"
        try:
            load_folder(Path(temp))
        except AiprError as error:
            return str(error)
    return None
