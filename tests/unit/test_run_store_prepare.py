from pathlib import Path

import pytest

from aipr.adapters.store import FileRunStore
from aipr.errors import UsageError


def test_prepare_creates_the_runs_folder(tmp_path: Path) -> None:
    FileRunStore(tmp_path / "a" / "runs").prepare()

    assert (tmp_path / "a" / "runs").is_dir()


def test_prepare_rejects_a_runs_folder_under_a_file(tmp_path: Path) -> None:
    (tmp_path / "blocker").write_text("x", encoding="utf-8")

    with pytest.raises(UsageError, match="blocker"):
        FileRunStore(tmp_path / "blocker" / "runs").prepare()
