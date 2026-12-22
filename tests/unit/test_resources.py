"""Unit tests of the resources a procedure names."""

import pytest

from aipr.errors import diagnostic_text
from aipr.language.parser import parse_procedure
from aipr.resources import ABSENT, OUTSIDE, Resource, is_inside, resources_of

SOURCE = """Procedure p "P."
Start "Input." {
  Next_Step run
}
Execute run "Run." {
  Use references/r.md, assets/a.md
  Run_Script scripts/x.py
  Next_Step ask
}
Task_Agent ask "Ask." {
  Use assets/b.md,
    assets/c.md
  TEMPLATE assets/p.md
  Next_Step end
}
End "Done." {
}
"""


@pytest.mark.parametrize(
    "path", ["assets/a.md", "references/a.md", "scripts/a.py", "assets/deep/a.md"]
)
def test_a_path_under_a_resource_directory_is_inside(path: str) -> None:
    assert is_inside(path)


@pytest.mark.parametrize(
    "path",
    [
        "tools/x.py",
        "hello.md",
        "assets",
        "assets/",
        "../x.py",
        "assets/../procedure.aip",
        "/no/such/hello.md",
        "C:/assets/x.md",
        "assets\\x.md",
        "assets/a\\b.md",
    ],
)
def test_any_other_path_is_outside(path: str) -> None:
    assert not is_inside(path)


def test_resources_come_by_line_with_the_line_of_their_clause() -> None:
    found = resources_of(parse_procedure(SOURCE))
    assert [(resource.path, resource.line) for resource in found] == [
        ("references/r.md", 6),
        ("assets/a.md", 6),
        ("scripts/x.py", 7),
        ("assets/b.md", 11),
        ("assets/c.md", 11),
        ("assets/p.md", 13),
    ]


@pytest.mark.parametrize(
    ("written", "one_line", "first"),
    [
        (
            "  Use references/r.md, assets/a.md\n  Run_Script scripts/x.py\n",
            "  Use assets/a.md Run_Script scripts/x.py\n",
            ["scripts/x.py", "assets/a.md"],
        ),
        (
            "  Use assets/b.md,\n    assets/c.md\n  TEMPLATE assets/p.md\n",
            "  Use assets/b.md Prompt assets/q.md\n",
            ["assets/q.md", "assets/b.md"],
        ),
    ],
    ids=["script", "prompt"],
)
def test_on_one_line_the_script_and_the_prompt_come_before_the_uses(
    written: str, one_line: str, first: list[str]
) -> None:
    found = resources_of(parse_procedure(SOURCE.replace(written, one_line)))
    line = next(resource.line for resource in found if resource.path == first[0])
    assert [resource.path for resource in found if resource.line == line] == first


@pytest.mark.parametrize(
    ("role", "reason", "message"),
    [
        ("is the Run_Script of", ABSENT, "x is the Run_Script of s but the file does not exist"),
        ("is the Prompt of", ABSENT, "x is the Prompt of s but the file does not exist"),
        (
            "is used in",
            OUTSIDE,
            "x is used in s but it is outside assets/, references/ and scripts/",
        ),
    ],
)
def test_a_diagnostic_names_the_path_the_clause_and_the_step(
    role: str, reason: str, message: str
) -> None:
    diagnostic = Resource("x", 4, role, "s").diagnostic(reason)
    assert diagnostic_text(diagnostic) == f"procedure.aip:4: error missing_file: {message}"
