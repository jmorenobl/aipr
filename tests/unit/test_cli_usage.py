from pathlib import Path

import pytest

from aipr.cli import main


@pytest.mark.parametrize("command", [["run", "folder"], ["make", "describe", "--out", "out"]])
def test_empty_agent_command_is_a_usage_error(
    command: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([*command, "--agent-cmd", "  "])

    assert code == 3
    assert "--agent-cmd" in capsys.readouterr().out


def test_make_into_an_existing_file_is_a_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "greet"
    target.write_text("keep me")

    code = main(["make", "describe", "--out", str(target), "--agent-cmd", "x"])

    assert code == 3
    assert "greet" in capsys.readouterr().out
    assert target.read_text() == "keep me"


def test_make_with_a_latin1_context_file_is_a_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    context = tmp_path / "policy.md"
    context.write_bytes("café".encode("latin-1"))
    out = tmp_path / "refunds"

    code = main(
        ["make", "describe", "--out", str(out), "--agent-cmd", "x", "--context", str(context)]
    )

    assert code == 3
    assert (
        f"cannot read context file {context}: expected UTF-8 text, got the byte 0xe9"
        in capsys.readouterr().out
    )
    assert not out.exists()


def test_make_with_a_missing_context_file_is_a_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = str(tmp_path / "nope.md")

    code = main(
        ["make", "describe", "--out", str(tmp_path / "o"), "--agent-cmd", "x", "--context", missing]
    )

    assert code == 3
    assert "cannot read context file" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["0", "-2", "many"])
def test_non_positive_or_non_numeric_max_attempts_is_a_usage_error(
    value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["run", "folder", "--agent-cmd", "x", "--max-attempts", value])

    assert code == 3
    assert "--max-attempts" in capsys.readouterr().out


def test_make_exits_2_when_the_agent_command_does_not_run(tmp_path: Path) -> None:
    code = main(
        ["make", "describe", "--out", str(tmp_path / "o"), "--agent-cmd", "/nonexistent/agent"]
    )
    assert code == 2
