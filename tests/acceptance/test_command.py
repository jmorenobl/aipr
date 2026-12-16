"""Acceptance tests of features/command.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/command.feature"


@scenario(
    FEATURE, "A Command after a Use is read as a clause, not as the description of the Use item"
)
def test_cmd_001() -> None: ...


@scenario(FEATURE, "The command may be a named string, and the keyword is read in any case")
def test_cmd_002() -> None: ...


@scenario(FEATURE, "Command may come before Run_Script, and may add no argument")
def test_cmd_003() -> None: ...


@scenario(FEATURE, "An Execute with a Command and no Run_Script is missing_clause")
def test_cmd_004() -> None: ...


@scenario(FEATURE, "A Command that starts another program is unsupported")
def test_cmd_005() -> None: ...


@scenario(FEATURE, "A Command that starts python3 is unsupported: the word is python")
def test_cmd_006() -> None: ...


@scenario(FEATURE, "A Command that launches a file other than the Run_Script is unsupported")
def test_cmd_007() -> None: ...


@scenario(FEATURE, "An option of the interpreter before the script is unsupported")
def test_cmd_008() -> None: ...


@scenario(FEATURE, "A Command of python alone is unsupported")
def test_cmd_009() -> None: ...


@scenario(FEATURE, "A Command whose quotes do not close is a syntax_error")
def test_cmd_010() -> None: ...


@scenario(FEATURE, "A Command with no word in it is a syntax_error")
def test_cmd_011() -> None: ...


@scenario(FEATURE, "Command with no string after it is a syntax_error")
def test_cmd_012() -> None: ...


@scenario(FEATURE, "A Command given by a name no named string has is unknown_name")
def test_cmd_013() -> None: ...


@scenario(FEATURE, "Command is not a clause of a Task_Agent")
def test_cmd_014() -> None: ...


@scenario(FEATURE, "A key and a step may be called command")
def test_cmd_015() -> None: ...
