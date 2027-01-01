from pathlib import Path

import pytest

from aipr.cli import main
from tests.unit.resuming import write_folder

SOURCE = """Procedure note "Write a note."

Start "Input." {
  amount: integer "The amount."
  Next_Step draft
}

Task_Agent draft "Write a note for {amount}." {
  Read amount
  Produce note: string "The note."
  Next_Step end
}

End "The output." {
  Read note
}
"""

MESSAGE = "--aip-home records only runs that cannot pause: step draft pauses"


def test_aip_home_without_an_agent_is_refused_naming_the_step_that_pauses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_folder(tmp_path, SOURCE)
    home = tmp_path / "home"

    code = main(["run", str(folder), "--inputs", '{"amount": 1}', "--aip-home", str(home)])

    assert code == 3
    assert MESSAGE in capsys.readouterr().out
    assert not home.exists()


def test_aip_home_with_a_step_configured_to_pause_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_folder(tmp_path, SOURCE)
    (folder / "aipr.toml").write_text("[steps.draft]\npause = true\n", encoding="utf-8")

    code = main(
        [
            "run",
            str(folder),
            "--inputs",
            '{"amount": 1}',
            "--agent-cmd",
            "never-called",
            "--runs-dir",
            str(tmp_path / "runs"),
            "--aip-home",
            str(tmp_path / "home"),
        ]
    )

    assert code == 3
    assert MESSAGE in capsys.readouterr().out
