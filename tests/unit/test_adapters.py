"""Unit tests of the adapters and the CLI, with every file under tmp_path."""

import json
import shlex
import sys
from pathlib import Path

import pytest

from aipr.adapters import processes
from aipr.adapters.processes import SubprocessAgent, SubprocessScripts
from aipr.adapters.store import FileRunStore
from aipr.cli import main
from aipr.errors import AgentUnavailableError
from aipr.parser import parse_procedure

AIP = """Procedure p "x"

Start "Input." {
  text: string "The text."
  Next_Step work
}

Task_Agent work "Do {text}" {
  Read text
  Produce out: string "Out."
  Next_Step end
}

End "Done." {
  Read out
}
"""


def _command(tmp_path: Path, source: str) -> str:
    script = tmp_path / "agent.py"
    script.write_text(source, encoding="utf-8")
    return shlex.join([sys.executable, str(script)])


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    target = tmp_path / "p"
    target.mkdir()
    (target / "procedure.aip").write_text(AIP, encoding="utf-8")
    return target


def test_agent_adapter_returns_stdout(tmp_path: Path) -> None:
    command = _command(tmp_path, "import sys\nprint(sys.stdin.read().upper())\n")
    assert SubprocessAgent(command).ask("hi").strip() == "HI"


def test_agent_adapter_reports_a_command_that_does_not_run() -> None:
    with pytest.raises(AgentUnavailableError, match="the agent command did not run: "):
        SubprocessAgent("/nonexistent/command").ask("hi")


def test_script_adapter_says_the_seconds_a_stopped_script_had(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("aipr.adapters.processes.SCRIPT_TIMEOUT_SECONDS", 0.2)
    # With its pipes closed, the time is spent waiting for the exit, not reading.
    source = "import os, time\nos.close(1)\nos.close(2)\ntime.sleep(30)\n"
    (tmp_path / "c.py").write_text(source, encoding="utf-8")

    assert SubprocessScripts(tmp_path).run("c.py", {}).timed_out == 0.2


def test_a_script_may_run_for_sixty_seconds() -> None:
    assert processes.SCRIPT_TIMEOUT_SECONDS == 60


def test_script_adapter_reports_exit_code_and_output(tmp_path: Path) -> None:
    (tmp_path / "c.py").write_text("print('bad')\nraise SystemExit(1)\n", encoding="utf-8")
    result = SubprocessScripts(tmp_path).run("c.py", {})
    assert (result.ok, result.output.strip()) == (False, "bad")


def test_script_adapter_passes_the_payload_on_stdin(tmp_path: Path) -> None:
    (tmp_path / "c.py").write_text("import sys\nprint(sys.stdin.read())\n", encoding="utf-8")
    assert json.loads(SubprocessScripts(tmp_path).run("c.py", {"a": 1}).output) == {"a": 1}


def test_script_adapter_resolves_only_the_arguments_that_are_files_of_the_folder(
    tmp_path: Path,
) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "motto.txt").write_text("m", encoding="utf-8")
    (tmp_path / "c.py").write_text(
        "import json, sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8"
    )
    words = ["assets/motto.txt", "assets", "assets/none.txt", "c.py", "$HOME", "{name}"]
    result = SubprocessScripts(tmp_path).run("c.py", {}, words)
    assert json.loads(result.output) == [str(tmp_path / "assets/motto.txt"), *words[1:]]


def test_store_writes_one_file_per_run(tmp_path: Path) -> None:
    FileRunStore(tmp_path / "runs").save("r1", {"done": True})
    assert json.loads((tmp_path / "runs" / "r1.json").read_text(encoding="utf-8")) == {"done": True}


def test_cli_runs_a_procedure(
    folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = _command(tmp_path, 'print(\'{"out": "ok"}\')\n')
    argv = ["run", str(folder), "--inputs", '{"text": "t"}', "--agent-cmd", command]
    code = main([*argv, "--runs-dir", str(tmp_path / "runs")])
    assert (code, json.loads(capsys.readouterr().out)["result"]) == (0, {"out": "ok"})


def test_cli_exits_2_when_the_run_fails(
    folder: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = _command(tmp_path, "print('no json')\n")
    argv = ["run", str(folder), "--inputs", '{"text": "t"}', "--agent-cmd", command]
    code = main([*argv, "--runs-dir", str(tmp_path / "runs"), "--max-attempts", "1"])
    assert (code, json.loads(capsys.readouterr().out)["failed_step"]) == (2, "work")


def test_cli_exits_3_for_invalid_inputs(folder: Path, tmp_path: Path) -> None:
    argv = ["run", str(folder), "--inputs", "[", "--agent-cmd", "x"]
    assert main([*argv, "--runs-dir", str(tmp_path)]) == 3


def test_cli_exits_3_for_missing_arguments() -> None:
    assert main(["run"]) == 3


def test_cli_exits_1_for_a_folder_without_procedure(tmp_path: Path) -> None:
    argv = ["run", str(tmp_path), "--agent-cmd", "x", "--runs-dir", str(tmp_path)]
    assert main(argv) == 1


def test_cli_reads_aipr_toml(folder: Path, tmp_path: Path) -> None:
    (folder / "aipr.toml").write_text("[steps.work]\nmax_attempts = 1\n", encoding="utf-8")
    command = _command(tmp_path, "print('no json')\n")
    argv = ["run", str(folder), "--inputs", '{"text": "t"}', "--agent-cmd", command]
    assert main([*argv, "--runs-dir", str(tmp_path / "runs")]) == 2


def test_the_sample_procedure_parses() -> None:
    assert parse_procedure(AIP).name == "p"


def test_agent_adapter_reads_output_that_is_not_utf8_without_crashing(tmp_path: Path) -> None:
    command = _command(tmp_path, "import sys\nsys.stdout.buffer.write(b'\\xff{}')\n")
    assert SubprocessAgent(command).ask("hi") == "\ufffd{}"


def test_agent_adapter_gives_the_last_stderr_line_of_a_silent_failure(tmp_path: Path) -> None:
    source = "import sys\nsys.stderr.write('warming\\nboom: no credit\\n')\nsys.exit(7)\n"
    answer = SubprocessAgent(_command(tmp_path, source)).ask("hi")
    assert answer == "the agent command exited with code 7: boom: no credit"
