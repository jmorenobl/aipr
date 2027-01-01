"""Pauses with what a caller, a clock or a run file may get wrong, and what a judge used."""

import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import pytest

from aipr import api
from aipr.errors import UsageError
from aipr.execution.answering import waited_seconds
from tests.unit.registries import StoppedClock
from tests.unit.test_pause_answering import GOOD, LaterClock, PausingStore, Scripts, _folder

TYPED_READ = """\
Procedure uses "Use each item."

Start "Input." {
  items: list "Items."
  Next_Step each
}

For each Over items As item, At_Most 4, Collect note Into notes {
  Task_Agent use "Use {item}." {
    Read item: integer "A count."
    Produce note: string "A note."
    Continue
  }
  Next_Step end
}

End "Output." {
  Read notes
}
"""
OPTIONS = api.RunOptions(run_id="r1", record_times=False)
NO_ZONE = datetime(2026, 1, 2, tzinfo=UTC).replace(tzinfo=None)


class CountingJudge:
    def ask(self, _request: api.AgentRequest) -> api.AgentReply:
        return api.AgentReply(text='{"pass": true}', usage=api.Usage(input_tokens=5))


def _ports(store: api.RunStore, clock: api.Clock | None = None) -> api.RunPorts:
    return api.RunPorts(
        agent=None,
        scripts=Scripts(),
        store=store,
        clock=clock or StoppedClock(),
        judge_for=lambda _text: CountingJudge(),
    )


def _paused(root: Path, config: str = "") -> tuple[api.LoadedProcedure, PausingStore]:
    loaded, store = _folder(root, config), PausingStore()
    api.run(loaded, {"text": "Hi"}, _ports(store), OPTIONS)
    return loaded, store


def test_nobody_is_asked_at_a_step_whose_reads_do_not_fit(tmp_path: Path) -> None:
    (tmp_path / "procedure.aip").write_text(TYPED_READ, encoding="utf-8")
    store = PausingStore()

    result = api.run(api.load(tmp_path), {"items": ["seven", 3]}, _ports(store), OPTIONS)

    assert result.failure is not None
    assert (result.status, result.failure.code) == ("failed", "invalid_input")


def test_a_clock_with_no_zone_is_refused_before_a_run_that_can_pause_starts(
    tmp_path: Path,
) -> None:
    store = PausingStore()
    with pytest.raises(UsageError, match="has no zone"):
        api.run(_folder(tmp_path), {"text": "Hi"}, _ports(store, LaterClock(NO_ZONE)), OPTIONS)
    assert store.saves == []


def test_a_clock_with_no_zone_is_refused_with_the_answers_and_the_pause_stands(
    tmp_path: Path,
) -> None:
    loaded, store = _paused(tmp_path)
    ports = _ports(store, LaterClock(NO_ZONE))
    with pytest.raises(UsageError, match="has no zone"):
        api.resume(loaded, deepcopy(store.runs["r1"]), ports, OPTIONS, api.PauseAnswers(1, GOOD))
    assert store.runs["r1"]["status"] == "paused"


def test_a_pause_dated_with_no_zone_counts_no_wait() -> None:
    assert waited_seconds("2026-01-01T00:00:00", datetime(2026, 1, 2, tzinfo=UTC)) == 0.0


@pytest.mark.parametrize(
    ("answers", "message"),
    [
        (api.PauseAnswers(1, [GOOD]), "answers must be a JSON object"),  # type: ignore[arg-type]
        (api.PauseAnswers(1, {0: GOOD}), "answers must be a JSON object"),  # type: ignore[dict-item]
        (api.PauseAnswers(1, {**GOOD, "note": {1}}), "answer note is not JSON"),  # type: ignore[dict-item]
        (api.PauseAnswers(True, GOOD), "pause_id must be a whole number"),
        (api.PauseAnswers("1", GOOD), "pause_id must be a whole number"),  # type: ignore[arg-type]
        (api.PauseAnswers(1, GOOD, 7), "answered_by must be text"),  # type: ignore[arg-type]
    ],
)
def test_answers_a_run_file_cannot_hold_are_refused_and_the_pause_stands(
    tmp_path: Path, answers: api.PauseAnswers, message: str
) -> None:
    loaded, store = _paused(tmp_path)
    with pytest.raises(UsageError, match=message):
        api.resume(loaded, deepcopy(store.runs["r1"]), _ports(store), OPTIONS, answers)
    assert store.runs["r1"]["status"] == "paused"


def test_what_the_judge_of_an_accepted_answer_used_is_in_its_entry(tmp_path: Path) -> None:
    loaded, store = _paused(tmp_path, '[steps.write]\njudge = "j"\ncriteria = "Be kind."\n')
    run_file = deepcopy(store.runs["r1"])

    api.resume(loaded, run_file, _ports(store), OPTIONS, api.PauseAnswers(1, GOOD))

    trace = json.loads(json.dumps(store.runs["r1"]["trace"]))
    log = next(entry["log"] for entry in trace if entry["step"] == "write")
    assert log[0]["judge_usage"]["input_tokens"] == 5


def test_a_run_file_too_deep_to_copy_cannot_be_cancelled(tmp_path: Path) -> None:
    _loaded, store = _paused(tmp_path)
    run_file = deepcopy(store.runs["r1"])
    deep: api.JsonValue = []
    for _ in range(5000):
        deep = [deep]
    run_file["state"] = {"text": deep}
    with pytest.raises(UsageError, match="run r1 cannot be cancelled"):
        api.cancel(run_file, store)
