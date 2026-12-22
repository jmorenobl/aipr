import pytest

from aipr.errors import ProcedureError
from aipr.language.commands import split_command
from aipr.language.parser import parse_procedure
from aipr.validation.structure import validate_structure

SOURCE = """Procedure shout "Shout."

Start "Input." {
  name: string "A name."
  Next_Step shout
}

Execute shout "Upper-case." {
  Read name
  Run_Script scripts/shout.py
  Use assets/config.json
  COMMAND
  Produce loud: string
  Next_Step end
}

End "Result." {
  Read loud
}
"""


def _with_command(clause: str) -> str:
    return SOURCE.replace("COMMAND", clause)


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("python s.py", ("python", "s.py")),
        ("  python   s.py --n 2 ", ("python", "s.py", "--n", "2")),
        ("python s.py 'two words' \"and more\"", ("python", "s.py", "two words", "and more")),
        ("python s.py ; | $HOME * >", ("python", "s.py", ";", "|", "$HOME", "*", ">")),
    ],
)
def test_command_is_split_into_words(text: str, words: tuple[str, ...]) -> None:
    assert split_command(text, "shout", 1) == words


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("python 'open", "does not split into words; check its quotes"),
        ("", "is empty; write the command line"),
        ("   ", "is empty; write the command line"),
    ],
)
def test_command_without_words_is_a_syntax_error(text: str, reason: str) -> None:
    with pytest.raises(ProcedureError) as caught:
        split_command(text, "shout", 7)
    assert str(caught.value) == (
        f"procedure.aip:7: error syntax_error: the Command of shout {reason}"
    )


@pytest.mark.parametrize(
    "clause",
    [
        'Command "python scripts/shout.py --times 2"',
        'command "python scripts/shout.py"',
    ],
)
def test_supported_command_is_kept_on_the_step(clause: str) -> None:
    procedure = parse_procedure(_with_command(clause))
    validate_structure(procedure)
    step = procedure.step("shout")
    assert step.command[:2] == ("python", "scripts/shout.py")
    assert step.command_line == 12


@pytest.mark.parametrize(
    ("command", "start"),
    [
        ("node scripts/shout.py", "node scripts/shout.py"),
        ("Python scripts/shout.py", "Python scripts/shout.py"),
        ("python -u scripts/shout.py", "python -u"),
        ("python scripts/other.py", "python scripts/other.py"),
        ("python", "python"),
    ],
)
def test_other_launch_is_unsupported(command: str, start: str) -> None:
    procedure = parse_procedure(_with_command(f'Command "{command}"'))
    with pytest.raises(ProcedureError) as caught:
        validate_structure(procedure)
    assert str(caught.value) == (
        f"procedure.aip:12: error unsupported: the Command of shout starts with '{start}': "
        "aipr launches a script only as 'python scripts/shout.py', followed by its arguments"
    )


def test_command_without_a_string_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match="expected a string after 'Command', got 'Produce'"):
        parse_procedure(_with_command("Command"))
