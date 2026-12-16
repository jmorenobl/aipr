"""Acceptance tests of features/script_launch.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/script_launch.feature"


@scenario(
    FEATURE,
    "A script that runs past its time fails the step with timeout, "
    "and the failure keeps the script and the seconds",
)
def test_scl_001() -> None: ...


@scenario(FEATURE, "A script whose name does not end in .py is launched with Python all the same")
def test_scl_002() -> None: ...
