"""Acceptance tests of features/command_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/command_run.feature"


@scenario(
    FEATURE, "The words after the script reach it as its arguments, and stdin arrives as ever"
)
def test_cmr_001() -> None: ...


@scenario(FEATURE, "No shell reads the command: its signs are words like any other")
def test_cmr_002() -> None: ...


@scenario(
    FEATURE,
    "A word that names a file of the procedure folder is handed over as the path of that file "
    "from where aipr was launched",
)
def test_cmr_003() -> None: ...


@scenario(
    FEATURE, "A word that names no file under the three directories is handed over as written"
)
def test_cmr_004() -> None: ...


@scenario(FEATURE, "A Command is not a template: a brace in it is a brace")
def test_cmr_005() -> None: ...


@scenario(FEATURE, "Requires is still checked before a script with a Command runs")
def test_cmr_006() -> None: ...


@scenario(FEATURE, "The trace entry of the step keeps the words of its Command, as written")
def test_cmr_007() -> None: ...


@scenario(
    FEATURE, "Without a Command the script is launched as ever and its trace entry has no command"
)
def test_cmr_008() -> None: ...
