"""The run-file store."""

import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from aipr.errors import StoreError, UsageError
from aipr.jsonio import parse_object
from aipr.model import JsonObject
from aipr.runs.run_ids import require_plain_run_id

if sys.platform != "win32":
    import fcntl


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
    except (TypeError, ValueError, RecursionError) as error:
        raise StoreError(f"cannot write run file {path}: {error}") from error
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, suffix=".tmp", delete=False, encoding="utf-8"
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
        temporary.replace(path)
    except (OSError, ValueError) as error:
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

    if sys.platform != "win32":

        def save_if_paused(self, run_id: str, record: JsonObject, pause_id: int) -> bool:
            """Save only while the stored run is paused at pause `pause_id`; the folder stays
            locked from reading the stored run to the end of the write, so one answer wins."""
            require_plain_run_id(run_id)
            try:
                locked = os.open(self.directory, os.O_RDONLY)
            except OSError as error:
                raise StoreError(f"cannot lock runs folder {self.directory}: {error}") from error
            try:
                fcntl.flock(locked, fcntl.LOCK_EX)
                if not self._is_paused_at(run_id, pause_id):
                    return False
                self.save(run_id, record)
                return True
            finally:
                os.close(locked)

    def _is_paused_at(self, run_id: str, pause_id: int) -> bool:
        try:
            stored = self.load(run_id)
        except UsageError:
            return False
        pause = stored.get("pause")
        return (
            stored.get("status") == "paused"
            and isinstance(pause, dict)
            and pause.get("id") == pause_id
        )

    def load(self, run_id: str) -> JsonObject:
        require_plain_run_id(run_id)
        path = self.directory / f"{run_id}.json"
        try:
            data = parse_object(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UsageError(f"cannot read run {run_id}") from error
        if data is None:
            raise UsageError(f"cannot read run {run_id}")
        return data
