import json
from pathlib import Path

import pytest

from aipr.adapters.aiphome import AipHomeStore
from aipr.adapters.store import FileRunStore
from aipr.errors import StoreError, UsageError


@pytest.fixture
def store(tmp_path: Path) -> FileRunStore:
    runs = FileRunStore(tmp_path / "runs")
    runs.prepare()
    return runs


def test_save_writes_the_record_as_json(store: FileRunStore) -> None:
    store.save("r1", {"done": True})

    assert json.loads((store.directory / "r1.json").read_text(encoding="utf-8")) == {"done": True}


def test_save_leaves_no_temporary_file(store: FileRunStore) -> None:
    store.save("r1", {"done": True})

    assert [path.name for path in store.directory.iterdir()] == ["r1.json"]


def test_a_failed_save_raises_a_store_error_naming_the_file(tmp_path: Path) -> None:
    (tmp_path / "runs").write_text("not a folder", encoding="utf-8")

    with pytest.raises(StoreError, match=r"cannot write run file .*r1\.json"):
        FileRunStore(tmp_path / "runs").save("r1", {"done": True})


def _refuse_replace(self: Path, target: Path) -> Path:
    raise OSError("disk full")


def test_a_failed_save_keeps_the_previous_run_file(
    store: FileRunStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.save("r1", {"step": 1})
    monkeypatch.setattr(Path, "replace", _refuse_replace)

    with pytest.raises(StoreError, match="disk full"):
        store.save("r1", {"step": 2})

    assert json.loads((store.directory / "r1.json").read_text(encoding="utf-8")) == {"step": 1}


def test_a_failed_save_removes_its_temporary_file(
    store: FileRunStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "replace", _refuse_replace)

    with pytest.raises(StoreError):
        store.save("r1", {"step": 1})

    assert list(store.directory.iterdir()) == []


def test_the_aip_home_store_writes_through_the_same_atomic_write(tmp_path: Path) -> None:
    home = AipHomeStore(tmp_path / "home")
    home.prepare()

    home.save("r1", {"done": True})

    assert [path.name for path in home.runs.iterdir()] == ["r1.json"]


def test_a_record_with_nan_is_refused_and_leaves_no_file(store: FileRunStore) -> None:
    with pytest.raises(StoreError, match="cannot write run file"):
        store.save("r1", {"bad": float("nan")})

    assert list(store.directory.iterdir()) == []


def test_a_run_file_with_nan_cannot_be_read(store: FileRunStore) -> None:
    (store.directory / "r1.json").write_text('{"status": NaN}', encoding="utf-8")

    with pytest.raises(UsageError, match="cannot read run r1"):
        store.load("r1")
