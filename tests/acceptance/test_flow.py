"""Acceptance tests of features/flow.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/flow.feature"


@scenario(FEATURE, "An unreachable step is reported at its line, and only the first in the file")
def test_flw_001() -> None: ...


@scenario(FEATURE, "A loop nothing enters is reported once, as the loop, at its header")
def test_flw_002() -> None: ...


@scenario(
    FEATURE, "A nested For nothing enters is reported as the For, inside a loop that is entered"
)
def test_flw_003() -> None: ...


@scenario(FEATURE, "A step nothing reaches inside a loop that is entered is reported as the step")
def test_flw_004() -> None: ...


@scenario(FEATURE, "A branch that leaves a For body is flow_leaves_body at the line of the branch")
def test_flw_005() -> None: ...


@scenario(FEATURE, "A Confidence_Below that leaves a body is flow_leaves_body at its own line")
def test_flw_006() -> None: ...


@scenario(
    FEATURE,
    "A Next_Step to the first step of a body is jump_into_body: a loop is entered by its name",
)
def test_flw_007() -> None: ...


@scenario(
    FEATURE, "A branch to the first step of a For body is jump_into_body at the line of the branch"
)
def test_flw_008() -> None: ...


@scenario(FEATURE, "A Confidence_Below that points into a body is jump_into_body at its own line")
def test_flw_009() -> None: ...


@scenario(
    FEATURE,
    "A loop's exit line that points into another loop's body is jump_into_body at the exit line",
)
def test_flw_010() -> None: ...


@scenario(FEATURE, "A nested loop is entered by its name and exits to a step of the body around it")
def test_flw_011() -> None: ...


@scenario(FEATURE, "Of two nested loops nothing enters, the outer one is reported")
def test_flw_012() -> None: ...
