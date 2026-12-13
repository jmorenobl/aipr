import pytest

from aipr.cli import main


@pytest.mark.parametrize("command", [["run", "folder"], ["make", "describe", "--out", "out"]])
def test_empty_agent_command_is_a_usage_error(
    command: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    code = main([*command, "--agent-cmd", "  "])

    assert code == 3
    assert "--agent-cmd" in capsys.readouterr().out
