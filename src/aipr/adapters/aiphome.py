"""The AIP home, where the reference-format records go, and the files that identify a bundle."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from aipr.adapters.store import make_runs_folder, write_json_atomically
from aipr.errors import UsageError
from aipr.model import JsonObject
from aipr.record import is_bundled
from aipr.resources import RESOURCE_DIRECTORIES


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


def read_config_bytes(folder: Path) -> bytes | None:
    """The bytes of aipr.toml as they are on disk, or None when the folder has none."""
    path = folder / "aipr.toml"
    if not path.exists():
        return None
    try:
        return path.read_bytes()
    except OSError as error:
        raise UsageError(f"cannot read {path}") from error


def read_bundle(folder: Path) -> tuple[bytes, dict[str, bytes]]:
    """The bytes of procedure.aip and of every bundled file, by relative POSIX path."""
    files: dict[str, bytes] = {}
    try:
        for directory in RESOURCE_DIRECTORIES:
            if (folder / directory).is_symlink():
                continue
            for path in (folder / directory).rglob("*"):
                relative = PurePosixPath(path.relative_to(folder).as_posix())
                if path.is_file() and is_bundled(relative):
                    files[str(relative)] = path.read_bytes()
        return (folder / "procedure.aip").read_bytes(), files
    except OSError as error:
        raise UsageError(f"cannot read {folder}") from error
