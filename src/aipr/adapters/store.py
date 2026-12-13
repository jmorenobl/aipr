"""The run-file store."""

import json
from dataclasses import dataclass
from pathlib import Path

from aipr.errors import UsageError
from aipr.model import JsonObject


@dataclass(frozen=True)
class FileRunStore:
    """Writes one JSON run file per run under a directory."""

    directory: Path

    def save(self, run_id: str, record: JsonObject) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        text = json.dumps(record, indent=2)
        (self.directory / f"{run_id}.json").write_text(text, encoding="utf-8")

    def load(self, run_id: str) -> JsonObject:
        path = self.directory / f"{run_id}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise UsageError(f"cannot read run {run_id}") from error
        if not isinstance(data, dict):
            raise UsageError(f"cannot read run {run_id}")
        return data
