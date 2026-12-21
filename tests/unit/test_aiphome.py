import json
from pathlib import Path

import pytest

from aipr.adapters.aiphome import AipHomeStore, read_bundle
from aipr.errors import UsageError


def test_save_writes_the_record_under_runs(tmp_path: Path) -> None:
    store = AipHomeStore(tmp_path / "home")
    store.prepare()
    store.save("r1", {"a": 1})
    assert json.loads((tmp_path / "home" / "runs" / "r1.json").read_text()) == {"a": 1}


def test_save_leaves_no_temporary_file(tmp_path: Path) -> None:
    store = AipHomeStore(tmp_path)
    store.prepare()
    store.save("r1", {})
    assert [path.name for path in (tmp_path / "runs").iterdir()] == ["r1.json"]


def test_prepare_fails_when_home_is_a_file(tmp_path: Path) -> None:
    (tmp_path / "taken").write_text("x")
    with pytest.raises(UsageError, match="cannot create runs folder"):
        AipHomeStore(tmp_path / "taken").prepare()


def test_read_bundle_takes_only_resource_files(tmp_path: Path) -> None:
    (tmp_path / "procedure.aip").write_bytes(b"src")
    (tmp_path / "aipr.toml").write_bytes(b"x")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.md").write_bytes(b"a")
    (tmp_path / "assets" / ".DS_Store").write_bytes(b"x")
    source, files = read_bundle(tmp_path)
    assert (source, files) == (b"src", {"assets/a.md": b"a"})


def test_read_bundle_fails_without_source(tmp_path: Path) -> None:
    with pytest.raises(UsageError, match="cannot read"):
        read_bundle(tmp_path)


def test_read_bundle_does_not_follow_a_resource_folder_that_is_a_link(tmp_path: Path) -> None:
    folder, elsewhere = tmp_path / "procedure", tmp_path / "elsewhere"
    folder.mkdir()
    elsewhere.mkdir()
    (folder / "procedure.aip").write_bytes(b"src")
    (elsewhere / "e.md").write_bytes(b"e")
    (folder / "references").symlink_to(elsewhere, target_is_directory=True)
    assert read_bundle(folder) == (b"src", {})
