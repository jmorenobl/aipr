"""Cancelling a paused run from outside, with in-memory fakes of the store."""

import json
from pathlib import Path

import pytest

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli import main
from aipr.errors import UsageError
from aipr.model import JsonObject
from tests.unit.test_pause import SavesOnly, _pause


class OnePauseStore:
    """A store that holds one run and saves only while it is paused at the pause asked for."""

    def __init__(self, stored: JsonObject) -> None:
        self.stored = stored

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.stored = record

    def save_if_paused(self, _run_id: str, record: JsonObject, pause_id: int) -> bool:
        pause = self.stored.get("pause")
        if self.stored["status"] != "paused" or not isinstance(pause, dict):
            return False
        if pause["id"] != pause_id:
            return False
        self.stored = record
        return True


def _paused_file() -> JsonObject:
    _result, store = _pause()
    return json.loads(json.dumps(store.saved[-1]))


def test_cancelling_a_paused_run_leaves_it_cancelled_without_its_pause() -> None:
    run_file = _paused_file()
    store = OnePauseStore(run_file)
    result = api.cancel(run_file, store)
    assert (result.status, result.run_id, "pause" in store.stored) == ("cancelled", "r1", False)


def test_a_cancelled_run_keeps_the_position_it_paused_at() -> None:
    run_file = _paused_file()
    store = OnePauseStore(run_file)
    api.cancel(run_file, store)
    assert store.stored["position"] == run_file["position"]


def test_a_cancelled_run_is_not_done() -> None:
    run_file = _paused_file()
    store = OnePauseStore(run_file)
    api.cancel(run_file, store)
    assert (store.stored["status"], store.stored["done"]) == ("cancelled", False)


def test_a_run_that_is_not_paused_cannot_be_cancelled() -> None:
    run_file = _paused_file() | {"status": "done"}
    with pytest.raises(UsageError, match="run r1 is done: only a paused run can be cancelled"):
        api.cancel(run_file, OnePauseStore(run_file))


def test_a_paused_run_file_without_a_readable_pause_cannot_be_cancelled() -> None:
    run_file = _paused_file() | {"pause": {"id": "one"}}
    with pytest.raises(UsageError, match="its run file does not say its pause"):
        api.cancel(run_file, OnePauseStore(run_file))


def test_a_store_that_cannot_save_only_if_paused_cannot_cancel() -> None:
    with pytest.raises(UsageError, match="the store has no save_if_paused"):
        api.cancel(_paused_file(), SavesOnly())


def test_a_cancel_after_the_pause_was_answered_is_told_it_is_over() -> None:
    run_file = _paused_file()
    answered = run_file | {"status": "done", "done": True}
    with pytest.raises(UsageError, match="pause 1 of run r1 is over"):
        api.cancel(run_file, OnePauseStore(answered))


def test_the_cancel_command_prints_the_run_cancelled(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = FileRunStore(tmp_path)
    store.save("r1", _paused_file())
    code = main(["cancel", "r1", "--runs-dir", str(tmp_path)])
    assert (code, json.loads(capsys.readouterr().out)) == (
        0,
        {"run_id": "r1", "done": False, "cancelled": True},
    )


def test_the_cancel_command_refuses_a_run_that_is_not_paused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    FileRunStore(tmp_path).save("r1", _paused_file() | {"status": "failed"})
    code = main(["cancel", "r1", "--runs-dir", str(tmp_path)])
    assert (code, "is failed: only a paused run can be cancelled" in capsys.readouterr().out) == (
        3,
        True,
    )


def test_a_cancelled_run_without_an_agent_pauses_again_with_a_new_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "asks"
    folder.mkdir()
    (folder / "procedure.aip").write_text(
        'Procedure asks "Ask."\n'
        'Start "In." {\n  text: string "Text."\n  Next_Step approve\n}\n'
        'Task_Agent approve "Approve {text}." {\n  Read text\n'
        '  Produce approved: string "Yes or no."\n  Next_Step end\n}\n'
        'End "Out." {\n  Read approved\n}\n',
        encoding="utf-8",
    )
    main(["run", "asks", "--inputs", '{"text": "Hi"}'])
    run_id = json.loads(capsys.readouterr().out)["run_id"]
    main(["cancel", run_id])
    capsys.readouterr()

    code = main(["resume", "asks", run_id])

    assert (code, json.loads(capsys.readouterr().out)["pause"]["id"]) == (4, 2)
