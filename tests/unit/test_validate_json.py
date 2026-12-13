import json
from pathlib import Path

import pytest

from aipr.cli import main

BROKEN = (
    'Procedure broken "No end."\n\nStart "Input." {\n  name: string "A name."\n  Next_Step end\n}\n'
)


def _folder(tmp_path: Path, text: str) -> Path:
    folder = tmp_path / "proc"
    folder.mkdir()
    (folder / "procedure.aip").write_text(text, encoding="utf-8")
    return folder


def test_validate_json_reports_diagnostic_of_invalid_procedure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["validate", str(_folder(tmp_path, BROKEN)), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert code == 1
    assert report["ok"] is False
    assert report["diagnostics"][0]["code"] == "missing_end"
    assert report["diagnostics"][0]["severity"] == "error"


def test_validate_json_reports_ok_for_valid_procedure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = 'Procedure fine "Ok."\n\nStart "Input." {\n  Next_Step end\n}\n\nEnd "Done." {\n}\n'
    code = main(["validate", str(_folder(tmp_path, text)), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert report == {"ok": True, "diagnostics": []}
