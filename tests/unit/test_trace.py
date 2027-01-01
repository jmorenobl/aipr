import pytest

from aipr.errors import UsageError
from aipr.model import JsonObject, JsonValue
from aipr.views.trace import format_entry, pause_lines, trace_entries, trace_view, waits_at

RECORD: JsonObject = {
    "trace": [
        {"step": "start", "kind": "start", "status": "ok", "attempts": 1},
        {"step": "classify", "kind": "agent", "status": "ok", "attempts": 2},
    ]
}


def test_entry_is_formatted_as_one_line() -> None:
    entry = trace_entries(RECORD, None)[1]
    assert format_entry(entry) == "classify agent ok attempts=2"


def test_body_entry_ends_with_its_pass() -> None:
    entry: JsonObject = {"step": "fix", "kind": "agent", "status": "ok", "attempts": 1, "pass": 2}
    assert format_entry(entry) == "fix agent ok attempts=1 pass=2"


def test_a_step_inside_nested_loops_shows_the_pass_of_every_loop() -> None:
    entry: JsonObject = {
        "step": "fix",
        "kind": "agent",
        "status": "ok",
        "attempts": 1,
        "pass": 2,
        "passes": [{"loop": "outer", "pass": 1}, {"loop": "inner", "pass": 2}],
    }
    assert format_entry(entry) == "fix agent ok attempts=1 pass=1.2"


def test_a_nested_loop_exit_shows_the_passes_of_the_loops_around_it() -> None:
    entry: JsonObject = {
        "step": "inner",
        "kind": "loop",
        "status": "ok",
        "iterations": 2,
        "reason": "times",
        "pass": 1,
        "passes": [{"loop": "outer", "pass": 1}],
    }
    assert format_entry(entry) == "inner loop ok iterations=2 reason=times pass=1"


def test_loop_entry_has_iterations_and_reason_but_no_attempts() -> None:
    entry: JsonObject = {
        "step": "revise",
        "kind": "loop",
        "status": "failed",
        "iterations": 3,
        "reason": "cap",
    }
    assert format_entry(entry) == "revise loop failed iterations=3 reason=cap"


def test_detailed_entry_lists_each_attempt_with_its_rejection() -> None:
    entry: JsonObject = {
        "step": "classify",
        "kind": "agent",
        "status": "ok",
        "attempts": 2,
        "log": [
            {"answer": {"tone": "furious"}, "rejection": "tone: not one of the labels"},
            {"answer": {"tone": "angry"}, "rejection": None},
        ],
    }
    assert format_entry(entry, detailed=True).splitlines()[1:] == [
        '  attempt 1: {"tone": "furious"} rejected: tone: not one of the labels',
        '  attempt 2: {"tone": "angry"} accepted',
    ]


def test_plain_entry_hides_the_attempt_log() -> None:
    entry: JsonObject = {"step": "s", "kind": "agent", "status": "ok", "attempts": 1, "log": []}
    assert format_entry(entry) == "s agent ok attempts=1"


def test_all_entries_are_kept_in_order() -> None:
    assert [e["step"] for e in trace_entries(RECORD, None)] == ["start", "classify"]


def test_step_filter_keeps_only_that_step() -> None:
    assert [e["step"] for e in trace_entries(RECORD, "start")] == ["start"]


def test_unknown_step_is_a_usage_error() -> None:
    with pytest.raises(UsageError):
        trace_entries(RECORD, "nope")


def test_record_without_trace_has_no_entries() -> None:
    assert trace_entries({}, None) == []


def test_a_loop_mark_without_its_pass_is_shown_as_none() -> None:
    entry: JsonObject = {
        "step": "fix",
        "kind": "agent",
        "status": "ok",
        "attempts": 1,
        "passes": [{"loop": "review"}],
    }
    assert format_entry(entry) == "fix agent ok attempts=1 pass=None"


def _task(index: int, passes: list[JsonValue]) -> JsonObject:
    return {"index": index, "pass": None, "passes": passes}


PAUSED: JsonObject = {
    "trace": RECORD["trace"],
    "pause": {
        "id": 1,
        "step": "approve",
        "tasks": [
            _task(0, []),
            _task(1, [{"loop": "each", "pass": 0}, {"loop": "inner", "pass": 2}]),
            "odd",
        ],
    },
}


def test_a_paused_run_has_one_line_per_task_that_waits() -> None:
    assert pause_lines(PAUSED, None) == [
        "approve agent paused attempts=0",
        "approve agent paused attempts=0 pass=1.3",
    ]


def test_the_pause_lines_of_another_step_are_none() -> None:
    assert pause_lines(PAUSED, "start") == []


def test_the_pause_lines_of_the_step_it_waits_at_are_all_its_tasks() -> None:
    assert len(pause_lines(PAUSED, "approve")) == 2


def test_a_run_that_is_not_paused_has_no_pause_lines() -> None:
    assert pause_lines(RECORD, None) == []


def test_a_pause_without_tasks_has_no_pause_lines() -> None:
    assert pause_lines({"pause": {"id": 1, "step": "s", "tasks": "odd"}}, None) == []


def test_a_task_pass_that_is_no_number_is_left_out_of_the_pause_line() -> None:
    record: JsonObject = {
        "pause": {"id": 1, "step": "s", "tasks": [_task(0, [{"loop": "l"}, "odd"])]}
    }
    assert pause_lines(record, None) == ["s agent paused attempts=0"]


def test_a_paused_run_waits_at_its_step_only() -> None:
    assert waits_at(PAUSED, "approve")
    assert not waits_at(PAUSED, "start")


def test_the_step_a_run_only_waits_at_can_be_asked_for() -> None:
    with pytest.raises(UsageError):
        trace_entries(PAUSED, "approve")
    assert trace_entries(PAUSED, "approve", allow_empty=True) == []


def _usage(tokens: int) -> JsonObject:
    return {"input_tokens": tokens, "cost_usd": None}


def test_the_json_trace_keeps_of_each_attempt_only_its_answer_and_its_rejection() -> None:
    entry: JsonObject = {
        "step": "reply",
        "kind": "agent",
        "log": [
            {
                "answer": {"reply": "no"},
                "rejection": "too short",
                "gate": "judge",
                "usage": _usage(100),
                "judge_usage": _usage(40),
            },
            {"answer": {"reply": "yes"}, "rejection": None, "usage": _usage(120)},
        ],
    }

    assert trace_view(entry)["log"] == [
        {"answer": {"reply": "no"}, "rejection": "too short"},
        {"answer": {"reply": "yes"}, "rejection": None},
    ]


def test_the_json_trace_does_not_change_the_run_file_entry() -> None:
    entry: JsonObject = {"log": [{"answer": 1, "rejection": None, "usage": _usage(1)}]}

    trace_view(entry)

    assert entry == {"log": [{"answer": 1, "rejection": None, "usage": _usage(1)}]}


def test_an_entry_without_a_log_is_printed_as_it_is() -> None:
    entry: JsonObject = {"step": "start", "kind": "start"}

    assert trace_view(entry) == entry


def test_an_attempt_that_is_no_object_is_printed_as_it_is() -> None:
    assert trace_view({"log": ["odd"]}) == {"log": ["odd"]}
