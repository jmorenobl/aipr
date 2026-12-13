import pytest

from aipr.errors import UsageError
from aipr.model import JsonObject
from aipr.trace import format_entry, trace_entries

RECORD: JsonObject = {
    "trace": [
        {"step": "start", "kind": "start", "status": "ok", "attempts": 1},
        {"step": "classify", "kind": "agent", "status": "ok", "attempts": 2},
    ]
}


def test_entry_is_formatted_as_one_line() -> None:
    entry = trace_entries(RECORD, None)[1]
    assert format_entry(entry) == "classify agent ok attempts=2"


def test_all_entries_are_kept_in_order() -> None:
    assert [e["step"] for e in trace_entries(RECORD, None)] == ["start", "classify"]


def test_step_filter_keeps_only_that_step() -> None:
    assert [e["step"] for e in trace_entries(RECORD, "start")] == ["start"]


def test_unknown_step_is_a_usage_error() -> None:
    with pytest.raises(UsageError):
        trace_entries(RECORD, "nope")


def test_record_without_trace_has_no_entries() -> None:
    assert trace_entries({}, None) == []
