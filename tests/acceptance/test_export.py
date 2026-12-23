"""Acceptance tests of features/export.feature: aipr.api.aip_record called in-process.

The ports of the library, the steps that run a procedure through it and the steps that export
a run live in conftest.py.
"""

from typing import TYPE_CHECKING

from pytest_bdd import parsers, scenario, when

if TYPE_CHECKING:
    from tests.acceptance.conftest import Library

FEATURE = "../../features/export.feature"


@scenario(FEATURE, "A finished run is exported")
def test_exp_001() -> None: ...


@scenario(FEATURE, "A cancelled run is refused")
def test_exp_002() -> None: ...


@scenario(FEATURE, "A run of another version of the procedure is refused")
def test_exp_003() -> None: ...


@scenario(FEATURE, "A run that never finished is refused")
def test_exp_004() -> None: ...


@scenario(FEATURE, "The record says its times in UTC")
def test_exp_005() -> None: ...


@scenario(FEATURE, "A time with no zone is refused")
def test_exp_006() -> None: ...


@when(parsers.re(r'^I add the line "(?P<line>[^"]+)" to "(?P<path>[^"]+)"$'))
def _add_line(library: "Library", line: str, path: str) -> None:
    target = library.root / path
    text = target.read_text(encoding="utf-8")
    if text and not text.endswith("\n"):
        text += "\n"
    target.write_text(text + line + "\n", encoding="utf-8")
