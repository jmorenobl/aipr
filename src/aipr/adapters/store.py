"""The run-file store."""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from aipr.errors import StoreError, UsageError
from aipr.jsonio import parse_object
from aipr.model import JsonObject


def make_runs_folder(folder: Path) -> None:
    """Create a runs folder up front so an unusable path fails before any step runs."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise UsageError(f"cannot create runs folder {folder}") from error


def write_json_atomically(path: Path, record: JsonObject) -> None:
    """Replace `path` with `record` in one step, so a failed write never leaves half a file."""
    try:
        text = json.dumps(record, indent=2, allow_nan=False)
    except ValueError as error:
        raise StoreError(f"cannot write run file {path}: {error}") from error
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, suffix=".tmp", delete=False, encoding="utf-8"
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
        temporary.replace(path)
    except OSError as error:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise StoreError(f"cannot write run file {path}: {error}") from error


@dataclass(frozen=True)
class FileRunStore:
    """Writes one JSON run file per run under a directory."""

    directory: Path

    def prepare(self) -> None:
        make_runs_folder(self.directory)

    def save(self, run_id: str, record: JsonObject) -> None:
        write_json_atomically(self.directory / f"{run_id}.json", record)

    def load(self, run_id: str) -> JsonObject:
        if not run_id or run_id == ".." or "/" in run_id or "\\" in run_id:
            raise UsageError(f"invalid run id {run_id}: it must be a plain name")
        path = self.directory / f"{run_id}.json"
        try:
            data = parse_object(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UsageError(f"cannot read run {run_id}") from error
        if data is None:
            raise UsageError(f"cannot read run {run_id}")
        return data
