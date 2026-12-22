"""Unit tests of the diagnostics a ProcedureError carries as data."""

from pathlib import Path

import pytest

from aipr import api
from aipr.errors import (
    Diagnostic,
    ProcedureError,
    config_diagnostic,
    diagnostic,
    diagnostic_text,
    folder_diagnostic,
)
from aipr.model import Procedure
from aipr.validation.warnings import procedure_warnings

OPEN = """\
Procedure open "Never ends."

Start "Input." {
  message: string "A message."
  Next_Step nowhere
}

End "The output." {
  Read message
}
"""
CHECKED = """\
Procedure checked "Asks once."

Start "Input." {
  message: string "A message."
  Next_Step s
}

Task_Agent s "Answer: {message}" {
  Read message
  Produce out: string "The answer."
  Next_Step end
}

End "The output." {
  Read out
}
"""


def test_an_error_at_a_line_of_the_procedure_names_its_file_line_code_and_message() -> None:
    error = diagnostic(5, "unknown_step: nowhere")

    assert error.diagnostics == (
        Diagnostic(
            severity="error",
            code="unknown_step",
            message="nowhere",
            file="procedure.aip",
            line=5,
        ),
    )


def test_the_text_of_an_error_is_formed_from_its_diagnostic() -> None:
    assert str(diagnostic(5, "unknown_step: nowhere")) == (
        "procedure.aip:5: error unknown_step: nowhere"
    )


def test_a_diagnostic_of_aipr_toml_has_its_file_and_no_line() -> None:
    error = config_diagnostic("invalid_config: steps must be a table")

    assert (error.diagnostics[0].file, error.diagnostics[0].line) == ("aipr.toml", None)
    assert str(error) == "aipr.toml: error invalid_config: steps must be a table"


def test_a_diagnostic_of_the_folder_has_no_file_and_no_line() -> None:
    error = folder_diagnostic("missing_end: the procedure has no End")

    assert (error.diagnostics[0].file, error.diagnostics[0].line) == (None, None)
    assert str(error) == "error missing_end: the procedure has no End"


def test_a_message_keeps_the_colons_after_the_code() -> None:
    error = folder_diagnostic("unknown_step: aipr.toml: x is not a Task_Agent step")

    assert (error.diagnostics[0].code, error.diagnostics[0].message) == (
        "unknown_step",
        "aipr.toml: x is not a Task_Agent step",
    )


def test_a_warning_is_told_with_its_severity() -> None:
    warning = Diagnostic(
        severity="warning", code="decide_reads_nothing", message="x", file="procedure.aip", line=3
    )

    assert diagnostic_text(warning) == "procedure.aip:3: warning decide_reads_nothing: x"


def test_a_procedure_error_keeps_every_diagnostic_it_was_given() -> None:
    first = Diagnostic(severity="error", code="a", message="one")
    second = Diagnostic(severity="error", code="b", message="two")

    assert ProcedureError(first, second).diagnostics == (first, second)


def test_loading_an_invalid_folder_raises_its_diagnostics(tmp_path: Path) -> None:
    (tmp_path / "procedure.aip").write_text(OPEN, encoding="utf-8")

    with pytest.raises(ProcedureError) as raised:
        api.load(tmp_path)

    assert raised.value.diagnostics == (
        Diagnostic(
            severity="error",
            code="unknown_step",
            message="nowhere",
            file="procedure.aip",
            line=5,
        ),
    )


def test_a_check_that_is_missing_is_a_diagnostic_of_the_folder(tmp_path: Path) -> None:
    (tmp_path / "procedure.aip").write_text(CHECKED, encoding="utf-8")
    (tmp_path / "aipr.toml").write_text(
        '[steps.s]\nchecks = ["scripts/check.py"]\n', encoding="utf-8"
    )

    with pytest.raises(ProcedureError) as raised:
        api.load(tmp_path)

    found = raised.value.diagnostics[0]
    assert (found.code, found.file, found.line) == ("missing_file", None, None)


def test_warnings_of_one_line_come_in_the_order_of_their_text() -> None:
    procedure = Procedure("p", (), unused_strings=(("zeta", 3), ("alpha", 3), ("last", 2)))

    messages = [found.message.split()[0] for found in procedure_warnings(procedure)]

    assert messages == ["last", "alpha", "zeta"]
