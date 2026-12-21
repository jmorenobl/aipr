from pathlib import Path

import pytest

from aipr.adapters.workspace import require_free_folder
from aipr.errors import UsageError


def test_a_missing_folder_is_free(tmp_path: Path) -> None:
    require_free_folder(tmp_path / "new")


def test_an_empty_folder_is_free(tmp_path: Path) -> None:
    require_free_folder(tmp_path)


def test_a_folder_with_files_is_refused(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("x", encoding="utf-8")
    with pytest.raises(UsageError, match="is not empty"):
        require_free_folder(tmp_path)


def test_a_file_is_refused_as_not_a_directory(tmp_path: Path) -> None:
    target = tmp_path / "greet"
    target.write_text("keep me", encoding="utf-8")
    with pytest.raises(UsageError, match="is not a directory"):
        require_free_folder(target)
    assert target.read_text(encoding="utf-8") == "keep me"


def test_a_path_under_a_file_is_refused_naming_the_path(tmp_path: Path) -> None:
    (tmp_path / "greet").write_text("keep me", encoding="utf-8")
    with pytest.raises(UsageError, match="greet/sub"):
        require_free_folder(tmp_path / "greet" / "sub")
