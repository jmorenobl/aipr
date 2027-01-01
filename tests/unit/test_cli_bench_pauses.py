from pathlib import Path

import pytest

from aipr.cli import main
from tests.unit.resuming import write_folder
from tests.unit.test_cli_aip_home_pauses import SOURCE

MESSAGE = "aipr bench runs only procedures that cannot pause: step draft pauses"


def _bench(folder: Path, runs: Path, *options: str) -> int:
    return main(
        [
            "bench",
            str(folder),
            "--inputs",
            '{"amount": 1}',
            "--agent-cmd",
            "never-called",
            "--runs-dir",
            str(runs),
            *options,
        ]
    )


def test_bench_of_a_step_configured_to_pause_is_refused_before_any_agent_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = write_folder(tmp_path, SOURCE)
    (folder / "aipr.toml").write_text("[steps.draft]\npause = true\n", encoding="utf-8")

    code = _bench(folder, tmp_path / "runs")

    assert code == 3
    assert MESSAGE in capsys.readouterr().out
