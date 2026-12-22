from datetime import UTC, datetime

from aipr.model import Field, JsonObject, Procedure, Step
from aipr.runs.record import RecordMeta, build_record

_NOW = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
_META = RecordMeta("b", "/t", "/w", _NOW, _NOW)
_PROCEDURE = Procedure(
    name="p", steps=(Step(name="start", kind="start", produces=(Field("a", "string"),)),)
)


def _checked(run: JsonObject) -> object:
    record = build_record(run, _PROCEDURE, _META)["run"]
    assert isinstance(record, dict)
    return record["requires_checked"]


def test_requires_checked_when_a_script_ran() -> None:
    run: JsonObject = {"status": "done", "trace": [{"kind": "script", "status": "ok", "step": "s"}]}
    assert _checked(run) is True


def test_requires_not_checked_without_a_script() -> None:
    run: JsonObject = {
        "status": "done",
        "trace": [{"kind": "start", "status": "ok", "step": "start"}],
    }
    assert _checked(run) is False


def test_requires_not_checked_after_requires_unmet() -> None:
    run: JsonObject = {
        "status": "failed",
        "trace": [{"kind": "script", "status": "failed", "step": "s"}],
        "failure": {"code": "requires_unmet", "step": "s", "message": "m"},
    }
    assert _checked(run) is False
