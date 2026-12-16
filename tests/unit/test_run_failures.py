"""Unit tests of how the CLI shows the failure of a run; no agent is ever launched."""

import json
from pathlib import Path

import pytest

from aipr.cli import main
from aipr.model import JsonObject

AIP = """Procedure p "Echo every note."

Start "The notes." {
  notes: list "The notes."
  Next_Step each
}

For each Over notes As note, At_Most 1, Collect out Into outs {
  Task_Agent work "Echo {note}" {
    Read note
    Produce out: string "The echo."
    Continue
  }

  Next_Step end
}

End "The echoes." {
  Read outs
}
"""


def _main(argv: list[str], capsys: pytest.CaptureFixture[str]) -> JsonObject:
    main(argv)
    printed: JsonObject = json.loads(capsys.readouterr().out)
    return printed


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "procedure.aip").write_text(AIP, encoding="utf-8")
    return tmp_path


def _run(folder: Path, notes: list[str], capsys: pytest.CaptureFixture[str]) -> JsonObject:
    inputs = json.dumps({"notes": notes})
    argv = ["run", str(folder), "--inputs", inputs, "--agent-cmd", "never-called"]
    return _main([*argv, "--runs-dir", str(folder / "runs")], capsys)


def _json_trace(folder: Path, run: JsonObject, capsys: pytest.CaptureFixture[str]) -> JsonObject:
    argv = ["trace", str(run["run_id"]), "--runs-dir", str(folder / "runs"), "--json"]
    return _main(argv, capsys)


def test_run_prints_the_code_of_a_failed_run(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(folder, ["a", "b"], capsys)["code"] == "loop_cap"


def test_run_prints_no_code_when_the_run_is_done(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "code" not in _run(folder, [], capsys)


def test_json_trace_shows_the_failure_of_the_run_file(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _run(folder, ["a", "b"], capsys)
    saved = folder / "runs" / f"{run['run_id']}.json"
    kept = json.loads(saved.read_text(encoding="utf-8"))["failure"]
    assert _json_trace(folder, run, capsys)["failure"] == kept


def test_json_trace_of_a_done_run_has_no_failure(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _run(folder, [], capsys)
    assert "failure" not in _json_trace(folder, run, capsys)
