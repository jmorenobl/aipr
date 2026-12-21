"""The AIP home, where the reference-format records go."""

from dataclasses import dataclass
from pathlib import Path

from aipr.adapters.store import make_runs_folder, write_json_atomically
from aipr.model import JsonObject


@dataclass(frozen=True)
class AipHomeStore:
    """Writes DIR/runs/<run_id>.json atomically."""

    home: Path

    @property
    def runs(self) -> Path:
        return self.home / "runs"

    def prepare(self) -> None:
        make_runs_folder(self.runs)

    def save(self, run_id: str, record: JsonObject) -> None:
        write_json_atomically(self.runs / f"{run_id}.json", record)
