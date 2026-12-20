"""The AIP home, where the reference-format records go, and the files that identify a bundle."""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from aipr.adapters.store import make_runs_folder
from aipr.errors import UsageError
from aipr.model import JsonObject
from aipr.record import is_bundled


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
        text = json.dumps(record, indent=2)
        with tempfile.NamedTemporaryFile(
            "w", dir=self.runs, suffix=".tmp", delete=False, encoding="utf-8"
        ) as temporary:
            temporary.write(text)
        Path(temporary.name).replace(self.runs / f"{run_id}.json")


def read_bundle(folder: Path) -> tuple[bytes, dict[str, bytes]]:
    """The bytes of procedure.aip and of every bundled file, by relative POSIX path."""
    files: dict[str, bytes] = {}
    try:
        for path in folder.rglob("*"):
            relative = PurePosixPath(path.relative_to(folder).as_posix())
            if path.is_file() and is_bundled(relative):
                files[str(relative)] = path.read_bytes()
        return (folder / "procedure.aip").read_bytes(), files
    except OSError as error:
        raise UsageError(f"cannot read {folder}") from error
