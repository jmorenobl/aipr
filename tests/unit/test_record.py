from datetime import UTC, datetime
from pathlib import PurePosixPath

from aipr.model import Field, JsonObject, Procedure, Step
from aipr.runs.record import RecordMeta, build_record, bundle_id, format_instant, is_bundled

META = RecordMeta(
    "b",
    "/t",
    "/w",
    datetime(2026, 3, 1, 10, 0, 0, 250999, tzinfo=UTC),
    datetime(2026, 3, 1, 10, 0, 7, tzinfo=UTC),
)


def test_route_entry_carries_what_it_read_and_where_it_went() -> None:
    procedure = Procedure(name="demo", steps=(Step("r", "route", reads=("tone",)),))
    run: JsonObject = {
        "status": "done",
        "state": {},
        "result": {},
        "trace": [
            {
                "step": "r",
                "kind": "route",
                "status": "ok",
                "input": {},
                "result": {},
                "read": "d.tone",
                "value": "calm",
                "to": "reply",
            }
        ],
    }
    record = build_record(run, procedure, META)["run"]
    assert isinstance(record, dict)
    history = record["history"]
    assert isinstance(history, list)
    entry = history[0]
    assert isinstance(entry, dict)
    assert [entry["read"], entry["check"], entry["value"], entry["to"]] == [
        "d.tone",
        None,
        "calm",
        "reply",
    ]


def _procedure() -> Procedure:
    return Procedure(name="demo", steps=())


def _done_run() -> JsonObject:
    return {
        "run_id": "r1",
        "status": "done",
        "result": {"a": 1},
        "state": {"a": 1},
        "trace": [
            {"step": "s", "kind": "start", "status": "ok", "attempts": 1, "at": "a1"},
            {
                "step": "t",
                "kind": "script",
                "status": "ok",
                "attempts": 1,
                "at": "a2",
                "pass": 2,
                "passes": [{"loop": "l", "pass": 2}],
            },
            {"step": "l", "kind": "loop", "status": "ok"},
            {"step": "x", "kind": "agent", "status": "failed"},
        ],
    }


def test_format_instant_truncates_to_milliseconds() -> None:
    assert format_instant(META.created) == "2026-03-01T10:00:00.250+00:00"


def test_bundle_id_depends_on_file_paths() -> None:
    assert bundle_id(b"s", {"assets/a": b"x"}) != bundle_id(b"s", {"assets/b": b"x"})


def test_bundle_id_ignores_insertion_order() -> None:
    first = bundle_id(b"s", {"assets/a": b"1", "assets/b": b"2"})
    assert first == bundle_id(b"s", {"assets/b": b"2", "assets/a": b"1"})


def test_hidden_files_are_bundled() -> None:
    assert is_bundled(PurePosixPath("assets/.notes"))


def test_pycache_and_ds_store_are_not_bundled() -> None:
    assert not is_bundled(PurePosixPath("scripts/__pycache__/x.pyc"))
    assert not is_bundled(PurePosixPath("assets/.DS_Store"))


def test_files_outside_resource_folders_are_not_bundled() -> None:
    assert not is_bundled(PurePosixPath("NOTES.md"))
    assert not is_bundled(PurePosixPath("aipr.toml"))


def test_done_run_has_no_position_or_error() -> None:
    run = build_record(_done_run(), _procedure(), META)["run"]
    assert isinstance(run, dict)
    assert (run["status"], run["position"], run["error"]) == ("done", None, None)


def test_history_skips_loops_and_failed_steps_and_counts_passes_from_zero() -> None:
    run = build_record(_done_run(), _procedure(), META)["run"]
    assert isinstance(run, dict)
    assert run["history"] == [
        {
            "step": "s",
            "kind": "Start",
            "pass": None,
            "passes": [],
            "at": "a1",
            "seconds": None,
            "input": None,
            "result": None,
        },
        {
            "step": "t",
            "kind": "Execute",
            "pass": 1,
            "passes": [{"loop": "l", "pass": 1}],
            "at": "a2",
            "seconds": None,
            "input": None,
            "result": None,
            "script": None,
            "stdin": None,
        },
    ]


def test_answers_are_written_as_answer_objects() -> None:
    procedure = Procedure(
        name="demo",
        steps=(
            Step("a", "agent", reads=("m",), produces=(Field("tone", "choice", labels=("x",)),)),
            Step("r", "route", reads=("tone",)),
        ),
    )
    run: JsonObject = {
        "status": "done",
        "state": {"m": "hi", "tone": "x"},
        "result": {"tone": "x"},
        "trace": [
            {
                "step": "a",
                "kind": "agent",
                "status": "ok",
                "input": {"m": "hi"},
                "result": {"tone": "x"},
            },
            {"step": "r", "kind": "route", "status": "ok", "input": {"tone": "x"}, "result": {}},
        ],
    }
    record = build_record(run, procedure, META)["run"]
    assert isinstance(record, dict)
    history = record["history"]
    assert isinstance(history, list)
    assert [record["state"], history[0], history[1]] == [
        {"m": "hi", "tone": {"value": "x"}},
        {
            "step": "a",
            "kind": "Task_Agent",
            "pass": None,
            "passes": [],
            "at": None,
            "seconds": None,
            "input": {"m": "hi"},
            "result": {"tone": {"value": "x"}},
            "prompt": None,
            "references": [],
            "answered_by": {"agent": "", "session": None},
            "waited_seconds": 0.0,
        },
        {
            "step": "r",
            "kind": "Route",
            "pass": None,
            "passes": [],
            "at": None,
            "seconds": None,
            "input": {"tone": {"value": "x"}},
            "result": {},
            "read": None,
            "check": None,
            "value": None,
            "to": None,
        },
    ]


def test_failed_script_run_carries_script_fields() -> None:
    failed: JsonObject = {
        "run_id": "r1",
        "status": "failed",
        "state": {},
        "trace": [],
        "failure": {
            "code": "script_failed",
            "step": "t",
            "message": "m",
            "script": "scripts/a.py",
            "exit_code": 1,
            "stderr": "",
        },
    }
    run = build_record(failed, _procedure(), META)["run"]
    assert isinstance(run, dict)
    assert run["position"] == "step:t"
    assert run["error"] == {
        "error": "script_failed",
        "step": "t",
        "message": "m",
        "pass": None,
        "passes": [],
        "script": "scripts/a.py",
        "exit_code": 1,
        "stderr": "",
    }


def test_failed_loop_is_positioned_at_the_loop() -> None:
    failed: JsonObject = {
        "status": "failed",
        "trace": [],
        "failure": {"code": "loop_cap", "step": None, "message": "m", "loop": "l"},
    }
    run = build_record(failed, _procedure(), META)["run"]
    assert isinstance(run, dict)
    assert run["position"] == "loop:l"
