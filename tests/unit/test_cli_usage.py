import pytest

from aipr.cli import main


@pytest.mark.parametrize("command", [["run", "folder"], ["make", "describe", "--out", "out"]])
def test_empty_agent_command_is_a_usage_error(
    command: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([*command, "--agent-cmd", "  "])

    assert code == 3
    assert "--agent-cmd" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["0", "-2", "many"])
def test_non_positive_or_non_numeric_max_attempts_is_a_usage_error(
    value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["run", "folder", "--agent-cmd", "x", "--max-attempts", value])

    assert code == 3
    assert "--max-attempts" in capsys.readouterr().out
