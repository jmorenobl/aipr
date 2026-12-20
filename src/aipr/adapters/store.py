"""The run-file store."""

import json
from dataclasses import dataclass
from pathlib import Path

from aipr.errors import UsageError
from aipr.model import JsonObject


def make_runs_folder(folder: Path) -> None:
    """Create a runs folder up front so an unusable path fails before any step runs."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise UsageError(f"cannot create runs folder {folder}") from error


@dataclass(frozen=True)
class FileRunStore:
    """Writes one JSON run file per run under a directory."""

    directory: Path

    def prepare(self) -> None:
        make_runs_folder(self.directory)

    def save(self, run_id: str, record: JsonObject) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        text = json.dumps(record, indent=2)
        (self.directory / f"{run_id}.json").write_text(text, encoding="utf-8")

    def load(self, run_id: str) -> JsonObject:
        if not run_id or run_id == ".." or "/" in run_id or "\\" in run_id:
            raise UsageError(f"invalid run id {run_id}: it must be a plain name")
        path = self.directory / f"{run_id}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UsageError(f"cannot read run {run_id}") from error
        if not isinstance(data, dict):
            raise UsageError(f"cannot read run {run_id}")
        return data
