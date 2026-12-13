"""Acceptance tests of features/graph.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/graph.feature"


@scenario(FEATURE, "The text graph names each step with its kind and its flow")
def test_gra_001() -> None: ...


@scenario(FEATURE, "The graph can be exported as Mermaid")
def test_gra_002() -> None: ...


@scenario(FEATURE, "An invalid procedure has no graph")
def test_gra_003() -> None: ...


@scenario(
    FEATURE,
    "The Mermaid graph draws the end as a node labelled end, never with the id end",
)
def test_gra_004() -> None: ...


@scenario(
    FEATURE,
    "A Route branch that goes straight to the end points at the same end node",
)
def test_gra_005() -> None: ...
