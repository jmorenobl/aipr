"""What the caller of aipr.api gives wrong, and whose error each one is."""

import json
import pickle
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from aipr import api
from aipr.adapters import FileRunStore, SubprocessAgent
from aipr.runs.record import format_instant
from tests.unit.registries import nested

PROCEDURE = """\
Procedure note "Sort a note."

Start "Input." {
  tags: list "Its tags."
  Next_Step sort
}

Task_Agent sort "Sort it." {
  Read tags
  Produce drawer: string "Where it goes."
  Next_Step check
}

Task_Agent check "Check it." {
  Read drawer
  Produce fine: string "Whether it is fine."
  Next_Step end
}

End "The output." {
  Read drawer
}
"""
ANSWER = '{"drawer": "top", "fine": "yes"}'
JUDGED = '[steps.sort]\njudge = "one"\n[steps.check]\njudge = "two"\n'
CHECKED = '[steps.sort]\nchecks = ["scripts/check.py"]\n'


class Agent:
    def __init__(self, *answers: str) -> None:
        self.answers = answers or (ANSWER,)
        self.asked = 0

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        if request.role == "judge":
            return api.AgentReply(text='{"pass": true}')
        self.asked += 1
        return api.AgentReply(text=self.answers[min(self.asked, len(self.answers)) - 1])


class Sandbox:
    """A script port with no room to run anything."""

    def run(
        self, _script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        raise api.AgentUnavailableError("no slot", role="sandbox")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class Store:
    def __init__(self) -> None:
        self.saved: list[api.JsonObject] = []

    def save(self, _run_id: str, record: api.JsonObject) -> None:
        self.saved.append(json.loads(json.dumps(record)))


class Clock:
    def __init__(self, zone: timezone | None = UTC) -> None:
        self.zone = zone

    def now(self) -> datetime:
        return datetime(2026, 1, 2, 12, tzinfo=self.zone)

    def monotonic(self) -> float:
        return 0.0


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    target = tmp_path / "note"
    (target / "scripts").mkdir(parents=True)
    (target / "scripts" / "check.py").write_text("", encoding="utf-8")
    (target / "procedure.aip").write_text(PROCEDURE, encoding="utf-8")
    return target


def _run(
    folder: Path,
    agent: Agent,
    store: api.RunStore,
    *,
    tags: api.JsonValue = None,
    run_id: str = "case-1",
    max_attempts: int = 3,
    decision_model: api.DecisionModel | None = None,
    clock: Clock | None = None,
    judge_for: Callable[[str], api.AgentPort | None] | None = None,
) -> api.RunResult:
    ports = api.RunPorts(
        agent=agent,
        scripts=Sandbox(),
        store=store,
        clock=clock or Clock(),
        judge_for=judge_for,
    )
    inputs: api.JsonObject = {"tags": ["new"] if tags is None else tags}
    return api.run(
        api.load(folder),
        inputs,
        ports,
        api.RunOptions(run_id=run_id, max_attempts=max_attempts, decision_model=decision_model),
    )


def test_a_judge_that_cannot_be_built_is_refused_before_anything_runs(folder: Path) -> None:
    (folder / "aipr.toml").write_text(JUDGED, encoding="utf-8")
    agent, store = Agent(), Store()

    with pytest.raises(api.UsageError, match="step check has a judge and judge_for gave none"):
        _run(folder, agent, store, judge_for={"one": Agent()}.get)

    assert (agent.asked, store.saved) == (0, [])


def test_an_error_building_a_judge_comes_out_before_anything_runs(folder: Path) -> None:
    (folder / "aipr.toml").write_text(JUDGED, encoding="utf-8")
    agent, store = Agent(), Store()

    with pytest.raises(KeyError):
        _run(folder, agent, store, judge_for={"one": Agent()}.__getitem__)

    assert (agent.asked, store.saved) == (0, [])


def test_judges_of_the_same_text_are_built_once(folder: Path) -> None:
    (folder / "aipr.toml").write_text(JUDGED.replace("two", "one"), encoding="utf-8")
    built: list[str] = []

    def judge_for(text: str) -> Agent:
        built.append(text)
        return Agent()

    assert _run(folder, Agent(), Store(), judge_for=judge_for).status == "done"
    assert built == ["one"]


def test_bad_inputs_are_refused_before_a_judge_is_built(folder: Path) -> None:
    (folder / "aipr.toml").write_text(JUDGED, encoding="utf-8")
    built: list[str] = []

    with pytest.raises(api.UsageError, match="tags"):
        _run(folder, Agent(), Store(), tags="no list", judge_for=built.append)

    assert built == []


def test_an_error_of_the_script_port_in_a_check_is_not_read_as_the_agents(folder: Path) -> None:
    (folder / "aipr.toml").write_text(CHECKED, encoding="utf-8")
    store = Store()

    with pytest.raises(api.AgentUnavailableError, match="no slot"):
        _run(folder, Agent(), store)

    assert store.saved[-1]["status"] == "running"


def test_an_answer_nested_too_deep_to_read_is_asked_again(folder: Path) -> None:
    agent = Agent("[" * 200_000, ANSWER)

    assert _run(folder, agent, Store()).status == "done"
    assert agent.asked == 3


@pytest.mark.parametrize(
    "tags",
    [[float("nan")], [datetime(2026, 1, 2, tzinfo=UTC)], [{"a"}], [("a", "b")], [{1: "a"}]],
    ids=["nan", "datetime", "set", "tuple", "number key"],
)
def test_an_input_that_is_not_json_is_refused_before_anything_runs(
    folder: Path, tags: api.JsonValue
) -> None:
    agent, store = Agent(), Store()

    with pytest.raises(api.UsageError, match="input tags is not JSON"):
        _run(folder, agent, store, tags=tags)

    assert (agent.asked, store.saved) == (0, [])


@pytest.mark.parametrize("run_id", ["a\0b", "a\ud800"])
def test_a_run_id_no_file_can_have_is_refused_and_can_be_printed(folder: Path, run_id: str) -> None:
    store = Store()

    with pytest.raises(api.UsageError, match="it must be a plain name") as raised:
        _run(folder, Agent(), store, run_id=run_id)

    assert str(raised.value).isascii()
    assert store.saved == []


@pytest.mark.parametrize(
    ("run_id", "value"), [("a\0b", 1), ("case-1", object())], ids=["name", "value"]
)
def test_a_run_file_that_cannot_be_written_is_a_store_error_and_leaves_nothing(
    tmp_path: Path, run_id: str, value: object
) -> None:
    record: dict[str, object] = {"value": value}

    with pytest.raises(api.StoreError, match="cannot write run file"):
        FileRunStore(tmp_path).save(run_id, record)  # type: ignore[arg-type]

    assert list(tmp_path.iterdir()) == []


def test_an_instant_is_written_in_utc() -> None:
    noon = datetime(2026, 1, 2, 12, tzinfo=timezone(timedelta(hours=2)))

    assert format_instant(noon) == "2026-01-02T10:00:00.000+00:00"


def test_a_clock_without_zone_is_refused_and_leaves_no_run_file(folder: Path) -> None:
    agent, store = Agent(), Store()

    with pytest.raises(api.UsageError, match="has no zone"):
        _run(folder, agent, store, clock=Clock(None))

    assert (agent.asked, store.saved) == (0, [])


@pytest.mark.parametrize("command", ["", "  "])
def test_an_empty_command_is_an_agent_that_did_not_run(command: str) -> None:
    request = api.AgentRequest(prompt="hi", run_id="r", step="s", attempt=1)

    with pytest.raises(api.AgentUnavailableError, match="the command is empty"):
        SubprocessAgent(command).ask(request)


def test_a_procedure_error_crosses_to_another_process_with_its_diagnostics(tmp_path: Path) -> None:
    with pytest.raises(api.ProcedureError) as raised:
        api.load(tmp_path / "nowhere")

    copy = pickle.loads(pickle.dumps(raised.value))

    assert (str(copy), copy.diagnostics) == (str(raised.value), raised.value.diagnostics)


def test_an_unavailable_agent_error_crosses_to_another_process_with_its_role() -> None:
    error = api.AgentUnavailableError("gone", role="judge")

    copy = pickle.loads(pickle.dumps(error))

    assert (str(copy), copy.cause, copy.role) == (str(error), "gone", "judge")


def test_the_target_of_a_record_is_where_the_folder_was_when_it_was_loaded(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(folder.parent)
    loaded = api.load(Path(folder.name))
    store = Store()
    ports = api.RunPorts(agent=Agent(), scripts=Sandbox(), store=store, clock=Clock())
    api.run(loaded, {"tags": []}, ports, api.RunOptions(run_id="case-1"))
    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")

    now = Clock().now()
    record = api.aip_record(loaded, store.saved[-1], workdir="/w", created=now, finished=now)

    assert record["target"] == str(folder.resolve())


def test_an_input_as_deep_as_allowed_is_kept_by_the_file_store(
    folder: Path, tmp_path: Path
) -> None:
    result = _run(folder, Agent(), FileRunStore(tmp_path), tags=nested(200))

    assert result.status == "done"
    assert FileRunStore(tmp_path).load("case-1")["status"] == "done"


def test_an_input_nested_deeper_is_refused_before_anything_runs(folder: Path) -> None:
    agent, store = Agent(), Store()

    with pytest.raises(api.UsageError, match="input tags is not JSON"):
        _run(folder, agent, store, tags=nested(202))

    assert (agent.asked, store.saved) == (0, [])


def test_an_answer_nested_too_deep_to_keep_is_asked_again(folder: Path, tmp_path: Path) -> None:
    deep = json.dumps({"drawer": "top", "extra": nested(300)})
    agent = Agent(deep, ANSWER)

    assert _run(folder, agent, FileRunStore(tmp_path)).status == "done"
    assert agent.asked == 3


def test_a_record_too_deep_to_write_is_a_store_error(tmp_path: Path) -> None:
    with pytest.raises(api.StoreError, match="cannot write run file"):
        FileRunStore(tmp_path).save("case-1", {"value": nested(5000)})

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("run_id", [5, None])
def test_a_run_id_that_is_no_text_is_refused(folder: Path, run_id: object) -> None:
    with pytest.raises(api.UsageError, match="it must be a plain name"):
        _run(folder, Agent(), Store(), run_id=run_id)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "model",
    [{"url": "http://m", "model": "d"}, api.DecisionModel("http://m", 7)],  # type: ignore[arg-type]
)
def test_a_decision_model_that_is_not_one_is_refused_before_anything_runs(
    folder: Path, model: object
) -> None:
    store = Store()

    with pytest.raises(api.UsageError, match="decision_model must be a DecisionModel"):
        _run(folder, Agent(), store, decision_model=model)  # type: ignore[arg-type]

    assert store.saved == []


@pytest.mark.parametrize("attempts", [2.5, "3", True])
def test_attempts_that_are_no_whole_number_are_refused_before_anything_runs(
    folder: Path, attempts: object
) -> None:
    store = Store()

    with pytest.raises(api.UsageError, match="max_attempts must be at least 1"):
        _run(folder, Agent(), store, max_attempts=attempts)  # type: ignore[arg-type]

    assert store.saved == []


@pytest.mark.parametrize("inputs", [None, [], {"tags": [], 1: "x"}])
def test_inputs_that_are_no_json_object_are_refused(folder: Path, inputs: object) -> None:
    ports = api.RunPorts(agent=Agent(), scripts=Sandbox(), store=Store(), clock=Clock())

    with pytest.raises(api.UsageError, match="inputs must be a JSON object"):
        api.run(api.load(folder), inputs, ports, api.RunOptions(run_id="r"))  # type: ignore[arg-type]
