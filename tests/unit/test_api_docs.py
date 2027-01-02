"""docs/api.md: its example runs as written and it names everything that is public."""

import re
import shutil
from pathlib import Path

import pytest

import aipr.adapters
import aipr.examples
from aipr import api

ROOT = Path(__file__).parents[2]
if ROOT.name == "mutants":
    pytest.skip("mutmut copies the tests and not docs/", allow_module_level=True)

PAGE = (ROOT / "docs/api.md").read_text(encoding="utf-8")


def _first_block(language: str, page: str = PAGE) -> str:
    found = re.search(rf"^```{language}\n(.*?)^```$", page, re.DOTALL | re.MULTILINE)
    assert found is not None, f"docs/api.md has no {language} block"
    return found.group(1)


def test_the_example_prints_what_the_page_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    name = "billing-support-agent"
    shutil.copytree(ROOT / "tests/fixtures/aip" / name, tmp_path / name)
    monkeypatch.chdir(tmp_path)

    exec(compile(_first_block("python"), "docs/api.md", "exec"), {"__name__": "example"})

    assert capsys.readouterr().out == _first_block("text")


def test_the_check_of_a_program_finds_every_example_right(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    section = PAGE.partition("## Checking your program")[2]
    monkeypatch.chdir(tmp_path)

    exec(compile(_first_block("python", section), "docs/api.md", "exec"), {"__name__": "example"})

    printed = capsys.readouterr().out.splitlines()
    assert printed == [f"{each.name} ok" for each in aipr.examples.EXAMPLES]


@pytest.mark.parametrize("name", [*api.__all__, *aipr.adapters.__all__, *aipr.examples.__all__])
def test_the_page_names_everything_public(name: str) -> None:
    assert re.search(rf"\b{name}\b", PAGE), f"docs/api.md does not name {name}"
