"""Acceptance tests of features/structure.feature; the steps live in conftest.py."""

from pytest_bdd import scenario

FEATURE = "../../features/structure.feature"


@scenario(FEATURE, "A procedure without Start is missing_start")
def test_str_001() -> None: ...


@scenario(FEATURE, "A Start written after the other steps is still where the procedure begins")
def test_str_002() -> None: ...


@scenario(FEATURE, "A Start written inside a loop body is start_in_loop at its line")
def test_str_003() -> None: ...


@scenario(FEATURE, "A second Start inside a For body is start_in_loop, not duplicate_step")
def test_str_004() -> None: ...


@scenario(
    FEATURE, "A Produce of a Task_Agent without a type is missing_type at the line of the Produce"
)
def test_str_005() -> None: ...


@scenario(
    FEATURE,
    "A Produce of an Execute without a type, with the next clause right after it, is missing_type",
)
def test_str_006() -> None: ...


@scenario(
    FEATURE,
    "A Task_Agent that does not say where it goes is missing_next_step, reported alone",
)
def test_str_007() -> None: ...


@scenario(FEATURE, "A Start that does not say where it goes is missing_next_step")
def test_str_008() -> None: ...


@scenario(FEATURE, "A step in a loop body with neither Next_Step nor Continue is missing_next_step")
def test_str_009() -> None: ...


@scenario(FEATURE, "An Execute without Run_Script is missing_clause at the line of the step")
def test_str_010() -> None: ...


@scenario(FEATURE, "A Next_Step to start is unknown_step: nothing goes back to Start")
def test_str_011() -> None: ...


@scenario(
    FEATURE, "A branch to a step that does not exist is unknown_step at the line of the branch"
)
def test_str_012() -> None: ...


@scenario(
    FEATURE,
    "A loop that exits to a step that does not exist is unknown_step at the line of its exit",
)
def test_str_013() -> None: ...


@scenario(
    FEATURE, "A type written in capitals is a syntax_error: types are lowercase names, not keywords"
)
def test_str_014() -> None: ...


@scenario(FEATURE, "A question type written in capitals is a syntax_error")
def test_str_015() -> None: ...


@scenario(
    FEATURE,
    "A Produce whose colon is followed by the next clause is a syntax_error that expects a type",
)
def test_str_016() -> None: ...


@scenario(FEATURE, "A Route without a Read is route_reads_one at the line of the Route")
def test_str_017() -> None: ...


@scenario(FEATURE, "A Route that reads two keys is route_reads_one at the line of the Route")
def test_str_018() -> None: ...


@scenario(FEATURE, "A second branch for one value is duplicate_branch at its line")
def test_str_019() -> None: ...


@scenario(
    FEATURE,
    "A Route with a repeated branch and a value without one is reported as duplicate_branch",
)
def test_str_020() -> None: ...


@scenario(FEATURE, "A word that is no type of the language is a syntax_error")
def test_str_021() -> None: ...


@scenario(FEATURE, "A Confidence_Below to a step that does not exist is unknown_step at its line")
def test_str_022() -> None: ...


@scenario(FEATURE, "A branch to start is unknown_step, as a Next_Step to it is")
def test_str_023() -> None: ...
