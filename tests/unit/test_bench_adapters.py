from pathlib import Path

import pytest

from aipr.adapters import clock
from aipr.adapters.counting import CallLog, CountingAgent, CountingDecisions
from aipr.adapters.workspace import copy_procedure, relative_files
from aipr.errors import StepFailedError
from aipr.model import JsonObject
from aipr.ports import HttpReply


class _Echo:
    def ask(self, prompt: str) -> str:
        return prompt.upper()


class _Broken:
    def ask(self, _prompt: str) -> str:
        raise StepFailedError("agent", "the agent command did not run: x")


class _Model:
    def post(self, _url: str, _body: JsonObject) -> HttpReply:
        return HttpReply(200, "{}")


def test_counting_agent_records_each_output() -> None:
    log = CallLog()
    assert CountingAgent(_Echo(), log).ask("hi") == "HI"
    assert log.outputs == ["HI"]


def test_counting_agent_records_a_call_that_did_not_run() -> None:
    log = CallLog()
    with pytest.raises(StepFailedError):
        CountingAgent(_Broken(), log).ask("hi")
    assert log.outputs == [None]


def test_counting_decisions_counts_each_request() -> None:
    log = CallLog()
    CountingDecisions(_Model(), log).post("http://x", {})
    assert log.decisions == 1


def test_procedure_copy_leaves_out_aipr_toml_and_is_deleted(tmp_path: Path) -> None:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / "procedure.aip").write_text("p", encoding="utf-8")
    (tmp_path / "aipr.toml").write_text("", encoding="utf-8")
    with copy_procedure(tmp_path) as copy:
        assert relative_files(copy) == ["procedure.aip", "scripts/a.py"]
    assert not copy.exists()


def test_clock_reads_a_monotonic_time() -> None:
    assert clock.monotonic() <= clock.monotonic()
