"""Unit tests of the version of a folder: the ids name the bytes that were loaded."""

from pathlib import Path

import pytest

from aipr.errors import UsageError
from aipr.loader import read_folder, read_version
from aipr.version import RunVersion, run_version

SOURCE = b"""Procedure p "P."

Start "Input." {
  text: string "The text."
  Next_Step ask
}

Task_Agent ask "Inline." {
  Read text
  Prompt assets/./ask.md
  Produce tone: string "The tone."
  Next_Step end
}

End "Done." {
  Read tone
}
"""
PROMPT = b"From\r\nfile"
CONFIG = b"[steps.ask]\r\nmax_attempts = 2\r\n"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    root = tmp_path / "procedure"
    (root / "assets").mkdir(parents=True)
    (root / "assets" / "ask.md").write_bytes(PROMPT)
    (root / "procedure.aip").write_bytes(SOURCE)
    return root


def _version(folder: Path) -> RunVersion:
    return read_version(folder, read_folder(folder))


def test_the_ids_are_those_of_the_raw_bytes(folder: Path) -> None:
    (folder / "aipr.toml").write_bytes(CONFIG)
    assert _version(folder) == run_version(SOURCE, {"assets/ask.md": PROMPT}, CONFIG)


def test_a_folder_without_aipr_toml_has_no_config_id(folder: Path) -> None:
    assert _version(folder).config_id is None


def test_a_change_after_loading_does_not_change_the_ids(folder: Path) -> None:
    (folder / "aipr.toml").write_bytes(CONFIG)
    before = _version(folder)
    loaded = read_folder(folder)
    for name in ("procedure.aip", "aipr.toml", "assets/ask.md"):
        (folder / name).write_bytes(b"changed")
    assert read_version(folder, loaded) == before


def test_a_file_no_step_names_is_in_the_bundle(folder: Path) -> None:
    (folder / "references").mkdir()
    (folder / "references" / "r.md").write_bytes(b"r")
    files = {"assets/ask.md": PROMPT, "references/r.md": b"r"}
    assert _version(folder) == run_version(SOURCE, files, None)


def test_a_skipped_file_is_not_in_the_bundle(folder: Path) -> None:
    before = _version(folder)
    (folder / "assets" / ".DS_Store").write_bytes(b"x")
    assert _version(folder) == before


def test_a_resource_folder_that_is_a_link_is_not_in_the_bundle(folder: Path) -> None:
    (folder / "assets").rename(folder.parent / "elsewhere")
    (folder / "assets").symlink_to(folder.parent / "elsewhere", target_is_directory=True)
    assert _version(folder) == run_version(SOURCE, {}, None)


def test_a_bundled_file_that_cannot_be_read_is_a_usage_error(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "assets" / "other.md").write_bytes(b"o")
    loaded = read_folder(folder)

    def refuse(_path: Path) -> bytes:
        raise PermissionError

    monkeypatch.setattr(Path, "read_bytes", refuse)
    with pytest.raises(UsageError, match="cannot read"):
        read_version(folder, loaded)


def test_an_aipr_toml_that_is_a_directory_is_a_usage_error(folder: Path) -> None:
    (folder / "aipr.toml").mkdir()
    with pytest.raises(UsageError, match="cannot read"):
        _version(folder)
