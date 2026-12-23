from aipr.cli.wiring import _program_name


def test_program_name_is_the_base_name_of_the_first_word() -> None:
    assert _program_name("/usr/bin/python3 -u agent.py") == "python3"


def test_program_name_is_empty_for_an_empty_command() -> None:
    assert _program_name("") == ""


def test_program_name_is_empty_for_an_unsplittable_command() -> None:
    assert _program_name("agent 'unclosed") == ""
