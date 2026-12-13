"""The run-file store."""

import json
from dataclasses import dataclass
from pathlib import Path

from aipr.model import JsonObject


@dataclass(frozen=True)
class FileRunStore:
    """Writes one JSON run file per run under a directory."""

    directory: Path

    def save(self, run_id: str, record: JsonObject) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        text = json.dumps(record, indent=2)
        (self.directory / f"{run_id}.json").write_text(text, encoding="utf-8")
