"""The answers to a pause, with in-memory fakes of the ports."""

import pickle
import threading
from collections.abc import Sequence
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from aipr import api
from aipr.adapters import FileRunStore
from aipr.cli import main
from aipr.errors import AnswerProblem, AnswersRefusedError, UsageError
from aipr.execution.answering import answers_by_task, read_pause, waited_seconds
from aipr.runs.position import GivenAnswer, Position, position_json, read_position
from tests.unit.registries import StoppedClock

NOTE = """\
Procedure note "Write a note."

Start "Input." {
  text: string "A text."
  Next_Step write
}

Task_Agent write "Write: {text}" {
  Read text
  Produce kind: choice [short, long] "The kind."
  Produce note: string "The note."
  Next_Step end
}

End "The output." {
  Read kind, note
}
"""
GOOD: api.JsonObject = {"kind": "short", "note": "Hi."}


class PausingStore:
    """Keeps the last run file of each run and saves only while the run is paused at the pause."""

    def __init__(self) -> None:
        self.runs: dict[str, api.JsonObject] = {}
        self.saves: list[api.JsonObject] = []
        self.lock = threading.Lock()

    def save(self, run_id: str, record: api.JsonObject) -> None:
        self.runs[run_id] = deepcopy(record)
        self.saves.append(deepcopy(record))

    def save_if_paused(self, run_id: str, record: api.JsonObject, pause_id: int) -> bool:
        with self.lock:
            stored = self.runs.get(run_id, {})
            pause = stored.get("pause")
            if stored.get("status") != "paused" or not isinstance(pause, dict):
                return False
            if pause.get("id") != pause_id:
                return False
            self.save(run_id, record)
            return True


class Scripts:
    """Runs no script but the checks: each fails with its text when it is given one."""

    def __init__(self, failing: dict[str, str] | None = None) -> None:
        self.failing = failing or {}
        self.ran: list[str] = []

    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        self.ran.append(script)
        reason = self.failing.get(script)
        return api.ScriptResult(ok=reason is None, output=reason or "", exit_code=int(bool(reason)))

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class Judge:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.asked = 0

    def ask(self, _request: api.AgentRequest) -> api.AgentReply:
        self.asked += 1
        return api.AgentReply(text=self.reply)


class LaterClock:
    """The clock of a run: `now` is given, and a monotonic one that moves with each reading."""

    def __init__(self, now: datetime) -> None:
        self.instant = now
        self.ticks = 0.0

    def now(self) -> datetime:
        return self.instant

    def monotonic(self) -> float:
        self.ticks += 0.5
        return self.ticks


def _folder(root: Path, config: str | None = None) -> api.LoadedProcedure:
    (root / "procedure.aip").write_text(NOTE, encoding="utf-8")
    if config is not None:
        (root / "aipr.toml").write_text(config, encoding="utf-8")
    return api.load(root)


def _ports(
    store: api.RunStore, scripts: Scripts | None = None, judge: Judge | None = None
) -> api.RunPorts:
    return api.RunPorts(
        agent=None,
        scripts=scripts or Scripts(),
        store=store,
        clock=StoppedClock(),
        judge_for=None if judge is None else (lambda _text: judge),
    )


def _options(**more: bool) -> api.RunOptions:
    return api.RunOptions(run_id="r1", **more)


def _paused(
    loaded: api.LoadedProcedure, store: PausingStore, ports: api.RunPorts | None = None
) -> api.JsonObject:
    api.run(loaded, {"text": "hi"}, ports or _ports(store), _options())
    return deepcopy(store.runs["r1"])


def _answer(
    loaded: api.LoadedProcedure,
    run_file: api.JsonObject,
    store: PausingStore,
    answers: api.JsonObject,
    ports: api.RunPorts | None = None,
) -> api.RunResult:
    given = api.PauseAnswers(1, answers, "ana")
    return api.resume(loaded, run_file, ports or _ports(store), _options(), given)


def _problems(
    error: pytest.ExceptionInfo[AnswersRefusedError],
) -> list[tuple[int, str | None, str]]:
    return [(each.task, each.key, each.message) for each in error.value.problems]


@pytest.fixture
def world(tmp_path: Path) -> tuple[api.LoadedProcedure, PausingStore, api.JsonObject]:
    loaded = _folder(tmp_path)
    store = PausingStore()
    return loaded, store, _paused(loaded, store)


def test_accepted_answers_finish_the_run_with_the_keys_the_end_reads(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    result = _answer(loaded, run_file, store, GOOD)
    assert result.status == "done"
    assert result.result == {"kind": {"value": "short"}, "note": "Hi."}


def test_the_first_save_after_an_answer_is_running_with_its_entry_and_no_pause(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    store.saves.clear()
    _answer(loaded, run_file, store, GOOD)
    first = store.saves[0]
    assert (first["status"], first["done"], "pause" in first) == ("running", False, False)
    assert first["position"] == {
        "step": "write",
        "exited": [],
        "loops": [],
        "answers": [
            {
                "step": "write",
                "passes": [],
                "updates": {"kind": {"value": "short"}, "note": "Hi."},
            }
        ],
    }
    assert first["resumes"] == [
        {"entries": 1, "status": "paused", "config_id": run_file["config_id"]}
    ]


def test_an_answered_task_has_the_trace_entry_of_an_agent_step(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    _answer(loaded, run_file, store, GOOD)
    entries = store.runs["r1"]["trace"]
    assert isinstance(entries, list)
    entry = entries[1]
    assert isinstance(entry, dict)
    assert (entry["step"], entry["kind"], entry["status"], entry["attempts"]) == (
        "write",
        "agent",
        "ok",
        1,
    )
    assert entry["answered_by"] == {"agent": "ana", "session": None}
    assert entry["log"] == [{"answer": GOOD, "rejection": None}]
    assert (entry["pause"], entry["prompt"], entry["input"]) == (1, "Write: hi", {"text": "hi"})
    assert entry["result"] == {"kind": {"value": "short"}, "note": "Hi."}
    assert "at" in entry


def test_the_entries_of_answers_have_no_time_in_a_run_that_records_none(
    tmp_path: Path,
) -> None:
    loaded, store = _folder(tmp_path), PausingStore()
    run_file = _paused(loaded, store)
    given = api.PauseAnswers(1, GOOD)
    api.resume(loaded, run_file, _ports(store), _options(record_times=False), given)
    entries = store.runs["r1"]["trace"]
    assert isinstance(entries, list)
    assert isinstance(entries[1], dict)
    assert "at" not in entries[1]
    assert entries[1]["answered_by"] == {"agent": None, "session": None}


def test_the_run_waited_from_its_pause_to_its_answer(tmp_path: Path) -> None:
    loaded, store = _folder(tmp_path), PausingStore()
    run_file = _paused(loaded, store)
    later = datetime(2026, 1, 2, tzinfo=UTC) + timedelta(seconds=90)
    ports = api.RunPorts(agent=None, scripts=Scripts(), store=store, clock=LaterClock(later))
    _answer(loaded, run_file, store, GOOD, ports)
    entries = store.runs["r1"]["trace"]
    assert isinstance(entries, list)
    entry = entries[1]
    assert isinstance(entry, dict)
    assert entry["waited_seconds"] == 90.0
    assert entry["seconds"] == 0.5


def test_waiting_is_never_negative() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert waited_seconds("2026-01-02T00:00:00.000+00:00", now) == 0.0
    assert waited_seconds("not an instant", now) == 0.0


def test_every_fault_is_named_in_the_order_of_produce_and_nothing_is_saved(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    store.saves.clear()
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, {"kind": "maybe", "extra": 1})
    assert _problems(refused) == [
        (0, "kind", "kind: 'maybe' is not one of the labels ['short', 'long']"),
        (0, "note", "note: missing from the answer"),
        (0, "extra", "extra: not a key of this answer"),
    ]
    assert store.saves == []
    assert str(refused.value) == (
        "the answers to pause 1 were refused:\n"
        "task 0: kind: 'maybe' is not one of the labels ['short', 'long']\n"
        "task 0: note: missing from the answer\n"
        "task 0: extra: not a key of this answer"
    )


def test_a_field_beside_the_value_of_an_answer_is_refused(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, {"kind": {"value": "short", "confidence": 1}, "note": "x"})
    assert _problems(refused) == [(0, "kind", "kind: unexpected field 'confidence'")]


def test_a_task_not_answered_and_one_that_does_not_exist_are_named(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, {"1": GOOD})
    assert _problems(refused) == [(0, None, "no answer"), (1, None, "there is no such task")]


def test_answers_by_index_are_taken_for_the_task_of_that_index(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    assert _answer(loaded, run_file, store, {"0": GOOD}).status == "done"


def test_keys_of_two_kinds_are_the_answer_of_the_only_task(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, {"0": GOOD, "kind": "short"})
    assert (0, "0", "0: not a key of this answer") in _problems(refused)


def test_an_index_with_a_zero_in_front_is_a_key_of_the_answer(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    _loaded, _store, run_file = world
    pause = read_pause(run_file["pause"])
    assert pause is not None
    assert answers_by_task(pause, {"00": GOOD}) == {0: {"00": GOOD}}


def test_several_tasks_are_answered_by_task_only(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    _loaded, _store, run_file = world
    pause = read_pause(run_file["pause"])
    assert pause is not None
    two = type(pause)(pause.id, pause.step, pause.since, (*pause.tasks, pause.tasks[0]))
    with pytest.raises(AnswersRefusedError, match="pause 1 has 2 tasks: give the answers by task"):
        answers_by_task(two, GOOD)


def test_no_judge_asks_when_a_check_of_the_task_fails(tmp_path: Path) -> None:
    config = '[steps.write]\nchecks = ["scripts/c.py"]\njudge = "j"\ncriteria = "Be kind."\n'
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "c.py").write_text("", encoding="utf-8")
    loaded, store = _folder(tmp_path, config), PausingStore()
    judge = Judge('{"pass": true}')
    ports = _ports(store, Scripts({"scripts/c.py": "too short"}), judge)
    run_file = _paused(loaded, store, ports)
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, GOOD, ports)
    assert [(each.gate, each.message) for each in refused.value.problems] == [
        ("check", "too short")
    ]
    assert judge.asked == 0


def test_a_judge_that_rejects_the_answers_refuses_them_with_its_reason(tmp_path: Path) -> None:
    config = '[steps.write]\njudge = "j"\ncriteria = "Be kind."\n'
    loaded, store = _folder(tmp_path, config), PausingStore()
    ports = _ports(store, judge=Judge('{"pass": false, "reason": "rude"}'))
    run_file = _paused(loaded, store, ports)
    with pytest.raises(AnswersRefusedError) as refused:
        _answer(loaded, run_file, store, GOOD, ports)
    assert refused.value.problems == (AnswerProblem(0, None, "judge", "rude"),)


def test_answers_a_judge_accepts_go_on(tmp_path: Path) -> None:
    config = '[steps.write]\njudge = "j"\ncriteria = "Be kind."\n'
    loaded, store = _folder(tmp_path, config), PausingStore()
    ports = _ports(store, judge=Judge('{"pass": true}'))
    run_file = _paused(loaded, store, ports)
    assert _answer(loaded, run_file, store, GOOD, ports).status == "done"


def test_a_run_that_is_not_paused_takes_no_answers(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    run_file["status"] = "done"
    with pytest.raises(UsageError, match="run r1 is done: only a paused run takes answers"):
        _answer(loaded, run_file, store, GOOD)


def test_answers_to_another_pause_are_refused(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    with pytest.raises(UsageError, match="run r1 is at pause 1, not 2"):
        api.resume(loaded, run_file, _ports(store), _options(), api.PauseAnswers(2, GOOD))


def test_a_paused_run_without_answers_is_asked_for_them(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    with pytest.raises(UsageError, match="run r1 is paused at write: give its answers, or cancel"):
        api.resume(loaded, run_file, _ports(store), _options())


def test_a_store_that_only_saves_is_refused_when_the_answers_come(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, _store, run_file = world

    class OnlySaves:
        def save(self, _run_id: str, _record: api.JsonObject) -> None:
            raise AssertionError("nothing should be saved")

    with pytest.raises(UsageError, match="no save_if_paused"):
        api.resume(loaded, run_file, _ports(OnlySaves()), _options(), api.PauseAnswers(1, GOOD))


def test_a_pause_answered_meanwhile_is_over(
    world: tuple[api.LoadedProcedure, PausingStore, api.JsonObject],
) -> None:
    loaded, store, run_file = world
    _answer(loaded, deepcopy(run_file), store, GOOD)
    with pytest.raises(UsageError, match="pause 1 of run r1 is over"):
        _answer(loaded, run_file, store, GOOD)


def test_an_error_of_refused_answers_can_be_copied_and_pickled() -> None:
    error = AnswersRefusedError(3, (AnswerProblem(0, "k", "type", "k: missing from the answer"),))
    for copy in (pickle.loads(pickle.dumps(error)), deepcopy(error)):
        assert copy.problems == error.problems
        assert str(copy) == str(error)


def test_answers_in_a_position_round_trip(tmp_path: Path) -> None:
    content = api.content_of(_folder(tmp_path)).procedure
    given = GivenAnswer("write", (), {"note": "x"})
    written = position_json(Position("write", {}, (), (given,)))
    assert read_position(written, content) == Position("write", {}, (), (given,))


@pytest.mark.parametrize(
    "answers",
    [
        "no",
        [5],
        [{"step": "write", "passes": "no", "updates": {}}],
        [{"step": "write", "passes": [{"loop": "x", "pass": 0}], "updates": {}}],
        [{"step": "write", "passes": [], "updates": []}],
    ],
)
def test_a_position_with_damaged_answers_is_not_one(tmp_path: Path, answers: api.JsonValue) -> None:
    content = api.content_of(_folder(tmp_path)).procedure
    damaged = position_json(Position("write"))
    damaged["answers"] = answers
    assert read_position(damaged, content) is None


def test_two_stores_over_one_folder_let_only_one_answer_win(tmp_path: Path) -> None:
    first, second = FileRunStore(tmp_path), FileRunStore(tmp_path)
    paused: api.JsonObject = {"status": "paused", "pause": {"id": 1}}
    first.save("r1", paused)
    assert first.save_if_paused("r1", {"status": "running"}, 1) is True
    assert second.save_if_paused("r1", {"status": "running"}, 1) is False


def test_a_file_store_saves_only_at_the_pause_it_is_told(tmp_path: Path) -> None:
    store = FileRunStore(tmp_path)
    store.save("r1", {"status": "paused", "pause": {"id": 2}})
    assert store.save_if_paused("r1", {"status": "running"}, 1) is False
    assert store.load("r1")["status"] == "paused"


def test_a_file_store_does_not_save_a_run_it_does_not_hold(tmp_path: Path) -> None:
    assert FileRunStore(tmp_path).save_if_paused("nobody", {"status": "running"}, 1) is False


def test_threads_answering_one_pause_have_one_winner(tmp_path: Path) -> None:
    store = FileRunStore(tmp_path)
    store.save("r1", {"status": "paused", "pause": {"id": 1}})
    wins: list[bool] = []

    def answer() -> None:
        wins.append(store.save_if_paused("r1", {"status": "running"}, 1))

    threads = [threading.Thread(target=answer) for _ in range(6)]
    for each in threads:
        each.start()
    for each in threads:
        each.join()
    assert wins.count(True) == 1


def test_the_cli_refuses_answers_without_a_pause_number(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    code = main(["resume", str(tmp_path), "r1", "--answers", "{}"])
    assert code == 3
    assert "--answers and --pause go together" in capsys.readouterr().out


def test_the_cli_refuses_answers_that_are_not_an_object(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    code = main(["resume", str(tmp_path), "r1", "--pause", "1", "--answers", "[]"])
    assert code == 3
    assert "--answers must be a JSON object" in capsys.readouterr().out
