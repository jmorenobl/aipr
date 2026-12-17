"""Acceptance tests of features/paths.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/paths.feature"


@scenario(FEATURE, "Run_Script followed by Produce expects a path, on the line of the Run_Script")
def test_pth_001() -> None: ...


@scenario(
    FEATURE,
    "Run_Script followed by Next_Step expects a path, and the step is not reported as unclosed",
)
def test_pth_002() -> None: ...


@scenario(
    FEATURE,
    "The alias Run followed by a keyword in lower case expects a path too, and names Run_Script",
)
def test_pth_003() -> None: ...


@scenario(FEATURE, "Prompt followed by Produce expects a path, on the line of the Prompt")
def test_pth_004() -> None: ...
