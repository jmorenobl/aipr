"""Acceptance tests of features/graph_loops.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/graph_loops.feature"


@scenario(
    FEATURE,
    "The Mermaid graph draws a loop as a subgraph with its head, its body and its exit",
)
def test_gra_006() -> None: ...


@scenario(
    FEATURE,
    "A Route branch to Continue points at the loop head, and a loop can exit to the end",
)
def test_gra_007() -> None: ...


@scenario(
    FEATURE,
    "Two loops in a row are two subgraphs, and the first one exits to the head of the second",
)
def test_gra_008() -> None: ...


@scenario(
    FEATURE,
    "The text graph gives each loop a line with its header, its first step and its exit",
)
def test_gra_009() -> None: ...


@scenario(
    FEATURE,
    "In the text graph a Continue, from a step or from a Route branch, goes to the loop",
)
def test_gra_010() -> None: ...


@scenario(FEATURE, "The text graph writes Else_Exit on the line of a loop that has it")
def test_gra_011() -> None: ...


@scenario(
    FEATURE,
    "The Mermaid graph draws a For loop as a subgraph titled For, with Collect in its head",
)
def test_gra_012() -> None: ...


@scenario(FEATURE, "The text graph gives a For loop the kind for")
def test_gra_013() -> None: ...
